from datetime import datetime, timezone
from difflib import SequenceMatcher
import json
import logging
import os
from pathlib import Path
import re
import threading
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from pydantic import BaseModel as _PydanticBaseModel, Field as _PydanticField
from app.core.config import Settings
from app.models.adventure import AdventureRound, StudentAdventureRoundRecord
from app.models.module_rounds import ModuleRound, StudentModuleRoundRecord
from app.models.rewards import DinoAccessory, StudentShopItem
from app.schemas.module_rounds import (
    AudioTranscribeResponse,
    ModuleAICoachRequest,
    ModuleAICoachResponse,
    ModuleRoundItemFeedback,
    ModuleRoundSubmitRequest,
    ModuleRoundSubmitResponse,
    ModuleSummaryOut,
    PronunciationWordEvaluateRequest,
    PronunciationWordEvaluateResponse,
    SpeakingAnswerEvaluateRequest,
    SpeakingAnswerEvaluateResponse,
    StudentModuleRoundOut,
    StudentModulesOverviewResponse,
)
from app.services.games_service import sync_student_rewards_and_progress
from app.services.gemini_client import call_gemini_generate_content, parse_gemini_json
from app.services.module_rounds_catalog import (
    DEFAULT_DINO_ACCESSORIES,
    MODULE_DEFINITIONS,
    MODULE_META_BY_KEY,
    build_mandatory_rounds_catalog,
)

NON_ALNUM_RE = re.compile(r"[^a-z0-9\s]")
logger = logging.getLogger("dinospeak.stt")


def class_band_for_level(class_level: int) -> str:
    if class_level <= 3:
        return "1-3"
    if class_level <= 5:
        return "4-5"
    if class_level <= 8:
        return "6-8"
    return "9-12"


def ensure_module_rounds_seeded(db: Session) -> None:
    """Idempotently ensure all 100 predefined rounds (1-20 published, 21-100 unpublished) exist across all 9 modules."""
    # Fast check: if class_scope=0 has >=900 rows and listening R1 already carries 4-band 5-question catalog, skip heavy scan
    total_default_cnt = int(
        db.execute(select(func.count(ModuleRound.id)).where(ModuleRound.class_scope == 0)).scalar_one()
    )
    if total_default_cnt >= 900:
        sample_lst = db.execute(
            select(ModuleRound).where(
                ModuleRound.module_key == "listening",
                ModuleRound.round_number == 1,
                ModuleRound.class_scope == 0,
            )
        ).scalar_one_or_none()
        sample_prn = db.execute(
            select(ModuleRound).where(
                ModuleRound.module_key == "pronunciation",
                ModuleRound.round_number == 1,
                ModuleRound.class_scope == 0,
            )
        ).scalar_one_or_none()
        if (
            sample_lst is not None
            and isinstance(sample_lst.class_variants, dict)
            and "1-3" in sample_lst.class_variants
            and "4-5" in sample_lst.class_variants
            and len((sample_lst.class_variants.get("1-3") or {}).get("items") or []) >= 5
            and sample_prn is not None
            and isinstance(sample_prn.class_variants, dict)
            and "1-3" in sample_prn.class_variants
        ):
            return

    existing_rows = list(
        db.execute(
            select(ModuleRound).where(ModuleRound.class_scope == 0)
        ).scalars().all()
    )
    existing_by_pair = {(r.module_key, r.round_number): r for r in existing_rows}

    catalog = build_mandatory_rounds_catalog()
    changed = False
    for row_data in catalog:
        key_pair = (row_data["module_key"], row_data["round_number"])
        existing_r = existing_by_pair.get(key_pair)
        if existing_r is None:
            db.add(ModuleRound(**row_data))
            changed = True
        elif (
            row_data["module_key"] in {"ai_tutor", "speaking", "pronunciation"}
            and isinstance(existing_r.class_variants, dict)
            and (
                not any(
                    isinstance(v, dict) and isinstance(v.get("items"), list) and len(v["items"]) > 0
                    for v in existing_r.class_variants.values()
                )
                or (
                    row_data["module_key"] in {"speaking", "pronunciation"}
                    and ("1-3" not in existing_r.class_variants or "4-5" not in existing_r.class_variants)
                )
            )
        ):
            # Upgrade legacy prompt-only or 3-band speaking/pronunciation rows cleanly without altering student progress or publish state
            existing_r.title = row_data["title"]
            existing_r.description = row_data["description"]
            existing_r.explanation = row_data["explanation"]
            existing_r.class_variants = row_data["class_variants"]
            existing_r.xp_reward = row_data["xp_reward"]
            existing_r.coins_reward = row_data["coins_reward"]
            changed = True
        elif (
            row_data["module_key"] == "listening"
            and isinstance(existing_r.class_variants, dict)
            and (
                "1-3" not in existing_r.class_variants
                or "4-5" not in existing_r.class_variants
                or len(((existing_r.class_variants.get("1-3") or {}).get("items") or [])) < 4
            )
        ):
            # Upgrade listening rounds to class-adapted 4-band multi-question format without altering student progress or publish state
            existing_r.title = row_data["title"]
            existing_r.description = row_data["description"]
            existing_r.explanation = row_data["explanation"]
            if row_data.get("audio_text"):
                existing_r.audio_text = row_data["audio_text"]
            existing_r.class_variants = row_data["class_variants"]
            existing_r.xp_reward = row_data["xp_reward"]
            existing_r.coins_reward = row_data["coins_reward"]
            changed = True
        elif (
            row_data["module_key"] in {"grammar", "vocabulary", "reading"}
            and isinstance(existing_r.class_variants, dict)
            and not any(
                isinstance(v, dict)
                and isinstance(v.get("items"), list)
                and len(v["items"]) > 0
                and isinstance(v["items"][0], dict)
                and "question_type" in v["items"][0]
                for v in existing_r.class_variants.values()
            )
        ):
            # Upgrade legacy grammar/vocabulary/reading catalog rows cleanly while preserving is_published and student progress
            existing_r.title = row_data["title"]
            existing_r.description = row_data["description"]
            existing_r.explanation = row_data["explanation"]
            if row_data.get("audio_text"):
                existing_r.audio_text = row_data["audio_text"]
            existing_r.class_variants = row_data["class_variants"]
            existing_r.xp_reward = row_data["xp_reward"]
            existing_r.coins_reward = row_data["coins_reward"]
            changed = True
    if changed:
        db.commit()


def ensure_dino_accessories_seeded(db: Session) -> list[DinoAccessory]:
    """Idempotently ensure the official Dino Accessories Shop catalog exists in PostgreSQL."""
    existing = list(
        db.execute(select(DinoAccessory).order_by(DinoAccessory.sort_order.asc(), DinoAccessory.id.asc()))
        .scalars()
        .all()
    )
    existing_by_code = {a.code: a for a in existing}
    changed = False
    for acc_data in DEFAULT_DINO_ACCESSORIES:
        cur = existing_by_code.get(acc_data["code"])
        if cur is None:
            obj = DinoAccessory(**acc_data, is_published=True, is_active=True)
            db.add(obj)
            existing_by_code[obj.code] = obj
            changed = True
        elif not cur.fit_config and acc_data.get("fit_config"):
            cur.fit_config = dict(acc_data["fit_config"])
            changed = True
    if changed:
        db.commit()
        existing = list(
            db.execute(select(DinoAccessory).order_by(DinoAccessory.sort_order.asc(), DinoAccessory.id.asc()))
            .scalars()
            .all()
        )
    return existing


def _select_content_for_class(round_obj: ModuleRound, class_level: int) -> dict[str, Any]:
    variants = dict(round_obj.class_variants or {})
    band = class_band_for_level(class_level)
    if isinstance(variants.get(band), dict):
        return dict(variants[band])
    legacy_candidates = (
        ("1-4", "1-3", "4-5", "5-8", "6-8", "9-12")
        if class_level <= 4
        else ("5-8", "4-5", "6-8", "1-4", "9-12")
        if class_level <= 8
        else ("9-12", "6-8", "5-8", "4-5", "1-4")
    )
    for fallback_key in legacy_candidates:
        if isinstance(variants.get(fallback_key), dict):
            return dict(variants[fallback_key])
    return variants


def _effective_rounds_for_student(
    db: Session,
    module_key: str,
    class_level: int,
    *,
    published_only: bool = True,
) -> list[ModuleRound]:
    """
    Merge default class_scope=0 rounds with any class-specific custom rounds (class_scope=class_level).
    Class-specific overrides win cleanly on the same round_number.
    """
    stmt = select(ModuleRound).where(
        ModuleRound.module_key == module_key,
        ModuleRound.class_scope.in_([0, class_level]),
    )
    if published_only:
        stmt = stmt.where(ModuleRound.is_published.is_(True))
    rows = list(db.execute(stmt.order_by(ModuleRound.round_number.asc(), ModuleRound.class_scope.asc())).scalars().all())

    by_num: dict[int, ModuleRound] = {}
    for r in rows:
        # Prefer exact class_scope match over 0 if both exist for the same round_number
        if r.round_number not in by_num or r.class_scope == class_level:
            by_num[r.round_number] = r
    return [by_num[n] for n in sorted(by_num.keys())]


def list_student_rounds_for_module(
    db: Session,
    student_id: int,
    class_level: int,
    module_key: str,
) -> list[StudentModuleRoundOut]:
    ensure_module_rounds_seeded(db)
    pub_rounds = _effective_rounds_for_student(db, module_key, class_level, published_only=True)

    rec_rows = db.execute(
        select(StudentModuleRoundRecord).where(
            StudentModuleRoundRecord.student_id == student_id,
            StudentModuleRoundRecord.module_key == module_key,
        )
    ).scalars().all()
    rec_by_num = {r.round_number: r for r in rec_rows}

    completed_nums = {n for n, rec in rec_by_num.items() if rec.status == "completed"}
    highest_completed = max(completed_nums, default=0)

    out: list[StudentModuleRoundOut] = []
    for mr in pub_rounds:
        rec = rec_by_num.get(mr.round_number)
        if mr.round_number in completed_nums:
            st = "completed"
        elif mr.round_number <= highest_completed + 1 or mr.round_number == 1:
            st = "unlocked"
        else:
            st = "locked"

        out.append(
            StudentModuleRoundOut(
                id=mr.id,
                module_key=mr.module_key,
                round_number=mr.round_number,
                class_scope=mr.class_scope,
                title=mr.title,
                description=mr.description,
                difficulty=mr.difficulty,
                min_pass_score=mr.min_pass_score,
                xp_reward=mr.xp_reward,
                coins_reward=mr.coins_reward,
                is_mandatory=mr.round_number <= 20,
                status=st,  # type: ignore[arg-type]
                best_score_percent=rec.best_score_percent if rec else 0,
                stars_earned=rec.stars_earned if rec else 0,
                attempts_count=rec.attempts_count if rec else 0,
                audio_text=mr.audio_text,
                audio_url=mr.audio_url,
                explanation=mr.explanation,
                content=_select_content_for_class(mr, class_level),
            )
        )
    return out


def get_student_modules_overview(
    db: Session,
    student_id: int,
    class_level: int,
    student_name: str,
) -> StudentModulesOverviewResponse:
    ensure_module_rounds_seeded(db)

    all_pub_counts_rows = db.execute(
        select(
            ModuleRound.module_key,
            func.count(func.distinct(ModuleRound.round_number)).filter(ModuleRound.is_published.is_(True)),
            func.count(func.distinct(ModuleRound.round_number)).filter(ModuleRound.is_published.is_(False)),
        )
        .where(ModuleRound.class_scope.in_([0, class_level]))
        .group_by(ModuleRound.module_key)
    ).all()
    counts_map = {str(mk): (int(pub), int(unpub)) for mk, pub, unpub in all_pub_counts_rows}

    completed_rows = db.execute(
        select(
            StudentModuleRoundRecord.module_key,
            func.count(func.distinct(StudentModuleRoundRecord.round_number)),
            func.coalesce(func.max(StudentModuleRoundRecord.round_number), 0),
        )
        .where(
            StudentModuleRoundRecord.student_id == student_id,
            StudentModuleRoundRecord.status == "completed",
        )
        .group_by(StudentModuleRoundRecord.module_key)
    ).all()
    comp_map = {str(mk): (int(cnt), int(mx)) for mk, cnt, mx in completed_rows}

    summaries: list[ModuleSummaryOut] = []
    total_completed = 0
    total_published = 0
    rec_key = "ai_tutor"
    rec_round = 1
    found_unfinished = False

    for meta in MODULE_DEFINITIONS:
        mk = meta["module_key"]
        pub_cnt, unpub_cnt = counts_map.get(mk, (20, 0))
        comp_cnt, max_comp = comp_map.get(mk, (0, 0))
        cur_rn = min(pub_cnt, max_comp + 1) if pub_cnt > 0 else 1
        pct = min(100, int(round((comp_cnt / max(1, pub_cnt)) * 100)))
        summaries.append(
            ModuleSummaryOut(
                module_key=mk,
                title=meta["title"],
                tamil_title=meta["tamil_title"],
                description=meta["description"],
                emoji=meta["emoji"],
                color_hex=meta["color_hex"],
                mandatory_rounds=20,
                published_rounds=pub_cnt,
                unpublished_additional_rounds=unpub_cnt,
                completed_rounds=comp_cnt,
                current_round_number=cur_rn,
                progress_percent=pct,
            )
        )
        total_completed += comp_cnt
        total_published += pub_cnt
        if not found_unfinished and comp_cnt < pub_cnt:
            rec_key = mk
            rec_round = cur_rn
            found_unfinished = True

    # Also summarize Adventure World progress cleanly in total_completed/published or recommended
    adv_pub = int(
        db.execute(
            select(func.count(AdventureRound.id)).where(AdventureRound.is_published.is_(True))
        ).scalar_one()
    )
    adv_unpub = int(
        db.execute(
            select(func.count(AdventureRound.id)).where(AdventureRound.is_published.is_(False))
        ).scalar_one()
    )
    adv_comp = int(
        db.execute(
            select(func.count(StudentAdventureRoundRecord.id)).where(
                StudentAdventureRoundRecord.student_id == student_id,
                StudentAdventureRoundRecord.status == "completed",
            )
        ).scalar_one()
    )
    summaries.append(
        ModuleSummaryOut(
            module_key="adventure_world",
            title="Dino Adventure World",
            tamil_title="டைனோ சாகச உலகம்",
            description="100-round jungle map adventure across 10 themed worlds!",
            emoji="🗺️",
            color_hex="#16A34A",
            mandatory_rounds=20,
            published_rounds=adv_pub,
            unpublished_additional_rounds=adv_unpub,
            completed_rounds=adv_comp,
            current_round_number=min(max(1, adv_pub), adv_comp + 1),
            progress_percent=min(100, int(round((adv_comp / max(1, adv_pub)) * 100))),
        )
    )

    return StudentModulesOverviewResponse(
        student_id=student_id,
        student_name=student_name,
        class_level=class_level,
        total_completed_rounds=total_completed + adv_comp,
        total_published_rounds=total_published + adv_pub,
        recommended_module_key=rec_key,
        recommended_round_number=rec_round,
        modules=summaries,
    )


def _norm_words(txt: str) -> str:
    return re.sub(r"\s+", " ", NON_ALNUM_RE.sub(" ", (txt or "").lower())).strip()


class _GeminiSpeakingEval(_PydanticBaseModel):
    corrected_sentence: str = _PydanticField(..., min_length=1)
    feedback_points: list[str] = _PydanticField(..., min_length=1)
    grammar_tip: str = _PydanticField(..., min_length=3)
    score_percent: int = _PydanticField(..., ge=0, le=100)


def _evaluate_speaking_locally(
    *,
    spoken_text: str,
    example_sentence: str,
    keywords: list[str],
    class_level: int,
    language: str = "en",
) -> SpeakingAnswerEvaluateResponse:
    cleaned = " ".join((spoken_text or "").strip().split())
    norm_str = _norm_words(cleaned)
    words = norm_str.split() if norm_str else []
    word_count = len(words)
    clean_kws = [str(k).strip().lower() for k in keywords if str(k).strip()]
    matched_kws = [k for k in clean_kws if k in norm_str]

    if not cleaned:
        msg_pts = (
            [
                "பதில் எதுவும் பதிவு செய்யப்படவில்லை.",
                "மைக்ரோஃபோன் மூலம் பேசவும் அல்லது கீழே தட்டச்சு செய்யவும்.",
            ]
            if language == "ta"
            else [
                "No spoken or typed sentence detected yet.",
                "Tap the microphone button to speak, or type your sentence in the box below.",
            ]
        )
        return SpeakingAnswerEvaluateResponse(
            accepted=False,
            score_percent=0,
            word_count=0,
            matched_keywords=[],
            corrected_sentence=example_sentence or "",
            feedback_points=msg_pts,
            grammar_tip=(
                "தொடங்க 'I...' அல்லது முழு ஆங்கில வாக்கியத்தை முயற்சிக்கவும்."
                if language == "ta"
                else "Try speaking or typing one complete English sentence with a subject and verb."
            ),
            engine_source="dinospeak-grammar-v1",
        )

    corrected = cleaned[0].upper() + cleaned[1:]
    corrected = re.sub(r"\bi\b", "I", corrected)
    grammar_fixes: list[str] = []

    if re.search(r"\bi\b", f" {cleaned} ") and not re.search(r"\bI\b", cleaned):
        grammar_fixes.append("Capitalize the pronoun 'I'.")
    if re.search(r"\b(he|she|it)\s+don't\b", cleaned, flags=re.IGNORECASE):
        corrected = re.sub(r"\b(he|she|it)\s+don't\b", r"\1 doesn't", corrected, flags=re.IGNORECASE)
        grammar_fixes.append("Use \"doesn't\" with singular subjects (he/she/it).")
    if re.search(r"\b(he|she|it)\s+(go|come|like|play|have|wake|eat)\b", cleaned, flags=re.IGNORECASE):
        fix_map = {
            "go": "goes",
            "come": "comes",
            "like": "likes",
            "play": "plays",
            "have": "has",
            "wake": "wakes",
            "eat": "eats",
        }
        def _repl_verb(m: re.Match[str]) -> str:
            v = m.group(2).lower()
            return f"{m.group(1)} {fix_map.get(v, v)}"
        corrected = re.sub(
            r"\b(he|she|it)\s+(go|come|like|play|have|wake|eat)\b",
            _repl_verb,
            corrected,
            flags=re.IGNORECASE,
        )
        grammar_fixes.append("Add -s/-es (or use 'has') with singular 'he/she/it' in simple present tense.")
    if re.search(r"\byesterday\b", cleaned, flags=re.IGNORECASE) and re.search(
        r"\b(go|come|see|eat|buy|make)\b", cleaned, flags=re.IGNORECASE
    ):
        past_map = {"go": "went", "come": "came", "see": "saw", "eat": "ate", "buy": "bought", "make": "made"}
        for base_v, past_v in past_map.items():
            corrected = re.sub(rf"\b{base_v}\b", past_v, corrected, flags=re.IGNORECASE)
        grammar_fixes.append("With past time words like 'yesterday', use past tense verbs ('went', 'saw', 'ate').")

    if corrected and corrected[-1] not in ".!?":
        corrected += "."

    min_target_words = 3 if class_level <= 3 else 4 if class_level <= 5 else 6 if class_level <= 8 else 8
    unique_words = len(set(words))
    # Accept diverse valid answers freely: score grammar, vocabulary variety, completeness & general question relevance
    has_pronoun_or_subject = bool(
        re.search(r"\b(i|we|you|he|she|they|it|my|our|the|this|that|students|friends|people)\b", norm_str)
    )
    has_verb_cue = bool(
        re.search(
            r"\b(am|is|are|was|were|wake|brush|wash|eat|drink|go|goes|went|play|read|write|learn|study|help|like|love|enjoy|visit|make|keep|save|feel|walk|wear|use|can|will|should)\b",
            norm_str,
        )
        or any(w.endswith(("ed", "ing")) for w in words)
    )
    kw_ratio = (len(matched_kws) / max(1, min(3, len(clean_kws)))) if clean_kws else 0.7
    len_score = min(40, int(round((word_count / max(1, min_target_words)) * 40)))
    vocab_score = min(20, int(round((unique_words / max(1, word_count)) * 20))) if word_count >= 2 else 8
    relevance_score = max(12 if (has_pronoun_or_subject and has_verb_cue and word_count >= 3) else 4, int(round(kw_ratio * 20)))
    structure_score = 20 - min(16, len(grammar_fixes) * 8)
    score_percent = max(25, min(100, int(round(len_score + vocab_score + relevance_score + structure_score))))

    feedback_points: list[str] = []
    if language == "ta":
        if len(grammar_fixes) == 0 and word_count >= min_target_words:
            feedback_points.append("இலக்கணம் & வாக்கிய அமைப்பு: மிகவும் தெளிவான, இயல்பான ஆங்கில வாக்கியம்!")
        elif grammar_fixes:
            feedback_points.append(f"இலக்கணம்: {' '.join(grammar_fixes)}")
        else:
            feedback_points.append("வாக்கிய அமைப்பு நன்று! இன்னும் சிறிது விவரம் சேர்க்கலாம்.")
        if matched_kws:
            feedback_points.append(f"பொருத்தம் & சொற்கள்: தலைப்புக்கு ஏற்ற சொற்கள் ({', '.join(matched_kws[:4])}).")
        elif has_verb_cue:
            feedback_points.append(f"பொருத்தம்: முழுமையான கருத்துடன் {unique_words} தனிச் சொற்கள் பயன்படுத்தியுள்ளீர்கள்.")
        else:
            feedback_points.append("தலைப்புக்கு ஏற்ற செயல் (Verb) மற்றும் முக்கியச் சொற்களைச் சேர்க்கவும்.")
        if word_count < min_target_words:
            feedback_points.append(f"குறைந்தது {min_target_words} சொற்களில் முழு வாக்கியமாகப் பேச முயற்சிக்கவும்.")
    else:
        if not grammar_fixes:
            feedback_points.append("Grammar & Structure: Clean, natural English sentence formation!")
        else:
            feedback_points.extend([f"Grammar: {g}" for g in grammar_fixes[:2]])

        if matched_kws:
            feedback_points.append(f"Relevance & Vocabulary: Strong topic words ({', '.join(matched_kws[:4])}).")
        elif has_pronoun_or_subject and has_verb_cue and word_count >= 3:
            feedback_points.append(f"Relevance & Vocabulary: Good varied answer using {unique_words} clear English words.")
        else:
            feedback_points.append("Relevance: Try expressing a complete subject + action answer to the question.")

        if word_count < min_target_words:
            feedback_points.append(
                f"Sentence Length: You spoke {word_count} word(s); add a little more detail ({min_target_words}+ words)."
            )

    grammar_tip = (
        grammar_fixes[0]
        if grammar_fixes
        else (
            "Great grammar, vocabulary, and complete sentence formation! Feel free to share even more detail."
            if language == "en"
            else "சிறப்பான இலக்கணம் மற்றும் சொல்லாட்சி! இதே போல் தெளிவாகப் பேசுங்கள்."
        )
    )

    return SpeakingAnswerEvaluateResponse(
        accepted=score_percent >= 60,
        score_percent=score_percent,
        word_count=word_count,
        matched_keywords=matched_kws,
        corrected_sentence=corrected,
        feedback_points=feedback_points[:3],
        grammar_tip=grammar_tip,
        engine_source="dinospeak-grammar-v1",
    )


def evaluate_speaking_exercise(
    *,
    db: Session,
    student_id: int,
    class_level: int,
    payload: SpeakingAnswerEvaluateRequest,
    settings: Settings,
) -> SpeakingAnswerEvaluateResponse:
    """Evaluate a single Speaking Practice response using Gemini Free Tier when available, else local analyzer."""
    local_eval = _evaluate_speaking_locally(
        spoken_text=payload.spoken_text,
        example_sentence=payload.example_sentence,
        keywords=payload.keywords,
        class_level=class_level,
        language=payload.language,
    )
    cleaned = " ".join((payload.spoken_text or "").strip().split())
    if not cleaned or not settings.GEMINI_API_KEY:
        return local_eval

    lang_note = (
        "Write feedback_points and grammar_tip in clear Tamil (தமிழ்) while keeping corrected_sentence in English."
        if payload.language == "ta"
        else "Write all fields in simple, encouraging English."
    )
    prompt = (
        f"You are DinoSpeak's English Speaking Coach evaluating a Class {class_level} student's spoken/typed response.\n"
        f"Do not ask for or include any personal student information.\n"
        f"{lang_note}\n"
        f"Prompt: {payload.prompt_text or 'Speak clearly in complete sentences.'}\n"
        f"Example model: {payload.example_sentence}\n"
        f"Student response: {cleaned}\n\n"
        "Return strict JSON:\n"
        '- "corrected_sentence": natural grammatically correct version of student response (preserve meaning)\n'
        '- "feedback_points": array of 2-3 short, constructive points about sentence structure, clarity, or details to add\n'
        '- "grammar_tip": one concise actionable grammar or sentence suggestion\n'
        '- "score_percent": honest integer 0-100 based only on grammar & completeness of the submitted response'
    )
    res = call_gemini_generate_content(
        api_key=settings.GEMINI_API_KEY,
        model=settings.GEMINI_MODEL,
        max_rpm=settings.GEMINI_MAX_RPM,
        payload={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3},
        },
        timeout=16.0,
    )
    if res.ok and res.text:
        try:
            parsed = _GeminiSpeakingEval.model_validate(parse_gemini_json(res.text))
            resolved = res.model_used or settings.GEMINI_MODEL
            # Keep deterministic word_count & matched_keywords grounded in real student input
            return SpeakingAnswerEvaluateResponse(
                accepted=parsed.score_percent >= 60,
                score_percent=parsed.score_percent,
                word_count=local_eval.word_count,
                matched_keywords=local_eval.matched_keywords,
                corrected_sentence=parsed.corrected_sentence,
                feedback_points=parsed.feedback_points[:3],
                grammar_tip=parsed.grammar_tip,
                engine_source=f"gemini:{resolved}",
            )
        except Exception:
            pass
    return local_eval


class _GeminiPronunciationEval(_PydanticBaseModel):
    feedback_points: list[str] = _PydanticField(..., min_length=1)
    pronunciation_guidance: str = _PydanticField(..., min_length=3)


def _evaluate_pronunciation_word_locally(
    *,
    target_word: str,
    recognized_word: str,
    phonetic: str,
    syllables: str,
    pronunciation_tip: str,
    has_audio_recording: bool,
    language: str = "en",
) -> PronunciationWordEvaluateResponse:
    target_clean = target_word.strip()
    target_norm = _norm_words(target_clean)
    rec_raw = " ".join((recognized_word or "").strip().split())
    rec_norm = _norm_words(rec_raw)
    syl_guide = syllables or target_clean
    phon_guide = phonetic or f"/{target_norm}/"
    base_tip = pronunciation_tip or f"Break '{target_clean}' into clear syllables: {syl_guide}."

    limitation_note = (
        "உலாவி பேச்சு அறிதல் சொல்லை அடையாளம் காண மட்டுமே உதவும்; Replay My Voice கேட்டு உங்கள் உச்சரிப்பைச் சரிபார்க்கவும்."
        if language == "ta"
        else "Speech recognition checks word clarity only (it cannot certify accent); tap Listen & Replay My Voice to compare!"
    )

    if not rec_norm and has_audio_recording:
        return PronunciationWordEvaluateResponse(
            matched=False,
            recognized_word="",
            target_word=target_clean,
            match_status="audio_only",
            headline=(
                "தெளிவான சொல் கேட்கப்படவில்லை — மீண்டும் முயற்சிக்கவும்!"
                if language == "ta"
                else f"No clear word recognized for '{target_clean}' — Try Again!"
            ),
            feedback_points=(
                [
                    "குரல் பதிவானது, ஆனால் தெளிவான ஆங்கிலச் சொல் அடையாளம் காணப்படவில்லை.",
                    "Replay My Voice மூலம் உங்கள் குரலைக் கேட்டு, மீண்டும் தெளிவாகச் சொல்லுங்கள்.",
                    f"அசை வழிகாட்டி: {syl_guide} ({phon_guide}).",
                ]
                if language == "ta"
                else [
                    "Audio was captured, but no clear target word could be recognized.",
                    "Never worries — tap Replay My Voice, listen slowly, and try saying the word clearly again!",
                    f"Break into gentle beats: {syl_guide} ({phon_guide}).",
                ]
            ),
            pronunciation_guidance=base_tip,
            limitation_note=limitation_note,
            engine_source="dinospeak-pronunciation-v1",
        )

    if not rec_norm:
        return PronunciationWordEvaluateResponse(
            matched=False,
            recognized_word="",
            target_word=target_clean,
            match_status="empty",
            headline=(
                "சொல் இன்னும் பதிவு செய்யப்படவில்லை"
                if language == "ta"
                else "No spoken word detected yet"
            ),
            feedback_points=(
                [
                    "முதலில் 🔊 அழுத்தி சரியான உச்சரிப்பைக் கேளுங்கள்.",
                    "பிறகு மைக்ரோஃபோனை அழுத்திச் சொல்லுங்கள் அல்லது நீங்கள் உச்சரித்த சொல்லைக் கீழே தட்டச்சு செய்யவும்.",
                ]
                if language == "ta"
                else [
                    "First tap Listen (🔊) to hear the correct pronunciation clearly.",
                    "Then tap Record Pronunciation and speak the word aloud (or type it if mic is unavailable).",
                ]
            ),
            pronunciation_guidance=base_tip,
            limitation_note=limitation_note,
            engine_source="dinospeak-pronunciation-v1",
        )

    tokens = rec_norm.split()
    best_ratio = SequenceMatcher(None, rec_norm, target_norm).ratio()
    if len(tokens) > 1:
        best_ratio = max(best_ratio, max(SequenceMatcher(None, tk, target_norm).ratio() for tk in tokens))
    exact_hit = target_norm in tokens or rec_norm == target_norm

    if exact_hit:
        return PronunciationWordEvaluateResponse(
            matched=True,
            recognized_word=rec_raw,
            target_word=target_clean,
            match_status="exact",
            headline=(
                f"சொல் சரியாக அடையாளம் காணப்பட்டது: '{target_clean}'"
                if language == "ta"
                else f"Word matched: '{target_clean}'!"
            ),
            feedback_points=(
                [
                    f"நீங்கள் கூறியது: '{rec_raw}' — '{target_clean}' உடன் பொருந்துகிறது.",
                    f"அசை வழிகாட்டி: {syl_guide} ({phon_guide}).",
                    "Listen & Replay My Voice மூலம் ஒலித் தெளிவையும் அழுத்தத்தையும் சரிபாருங்கள்.",
                ]
                if language == "ta"
                else [
                    f"Recognized '{rec_raw}', matching target '{target_clean}'.",
                    f"Syllable beats: {syl_guide} ({phon_guide}).",
                    "Compare Listen vs Replay My Voice to check vowel warmth and ending clarity!",
                ]
            ),
            pronunciation_guidance=base_tip,
            limitation_note=limitation_note,
            engine_source="dinospeak-pronunciation-v1",
        )

    if best_ratio >= 0.72:
        return PronunciationWordEvaluateResponse(
            matched=True,
            recognized_word=rec_raw,
            target_word=target_clean,
            match_status="close",
            headline=(
                f"நெருக்கமான முயற்சி! கேட்ட சொல்: '{rec_raw}'"
                if language == "ta"
                else f"Very close! Heard '{rec_raw}' for '{target_clean}'"
            ),
            feedback_points=(
                [
                    f"நீங்கள் கூறியது '{rec_raw}', இலக்கு சொல் '{target_clean}'.",
                    f"ஒவ்வொரு அசையையும் மெதுவாக உச்சரிக்கவும்: {syl_guide}.",
                    "🔊 கேட்டு மீண்டும் ஒருமுறை முயற்சித்தால் இன்னும் தெளிவாகும்!",
                ]
                if language == "ta"
                else [
                    f"Recognized '{rec_raw}' — very close to target '{target_clean}'.",
                    f"Slow down slightly on syllables: {syl_guide} ({phon_guide}).",
                    "Tap Listen once more, then Retry if you want an exact word match!",
                ]
            ),
            pronunciation_guidance=base_tip,
            limitation_note=limitation_note,
            engine_source="dinospeak-pronunciation-v1",
        )

    return PronunciationWordEvaluateResponse(
        matched=False,
        recognized_word=rec_raw,
        target_word=target_clean,
        match_status="mismatch",
        headline=(
            f"தவறான சொல் கேட்கப்பட்டது: '{rec_raw}' (இலக்கு: '{target_clean}')"
            if language == "ta"
            else f"Heard '{rec_raw}' instead of '{target_clean}'"
        ),
        feedback_points=(
            [
                f"பதிவு செய்த சொல் '{rec_raw}' இலக்கு சொல்லான '{target_clean}' உடன் பொருந்தவில்லை.",
                f"அசைகளைப் பிரித்துப் படியுங்கள்: {syl_guide} ({phon_guide}).",
                "தெளிவாக மைக்ரோஃபோனுக்கு அருகே உரக்கச் சொல்லி மீண்டும் முயற்சிக்கவும்.",
            ]
            if language == "ta"
            else [
                f"Recognized '{rec_raw}', which differs from '{target_clean}'.",
                f"Break the word down clearly: {syl_guide} ({phon_guide}).",
                "Tap Listen (🔊), speak slowly near your microphone, and hit Retry!",
            ]
        ),
        pronunciation_guidance=base_tip,
        limitation_note=limitation_note,
        engine_source="dinospeak-pronunciation-v1",
    )


_VOSK_LOCK = __import__("threading").Lock()
_VOSK_MODEL: Any = None
_VOSK_LAST_ERROR: str = ""
_SILENT_PCM = b"__SILENT__"
_VOSK_MODEL_NAME = "vosk-model-small-en-us-0.15"
_VOSK_MODEL_URLS = (
    "https://huggingface.co/rhasspy/vosk-models/resolve/main/en/vosk-model-small-en-us-0.15.zip",
    "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip",
)


def _resolve_vosk_cache_dirs() -> list[Path]:
    import os
    import tempfile
    from pathlib import Path

    candidates: list[Path] = []
    env_dir = (os.environ.get("DINOSPEAK_VOSK_MODEL_DIR") or "").strip()
    if env_dir:
        candidates.append(Path(env_dir))
    tmp = Path(tempfile.gettempdir())
    candidates.append(tmp / "dinospeak_vosk" / _VOSK_MODEL_NAME)
    candidates.append(tmp / "vosk_test_cache" / _VOSK_MODEL_NAME)
    return candidates


def _ensure_vosk_model() -> Any:
    global _VOSK_MODEL, _VOSK_LAST_ERROR
    if _VOSK_MODEL is not None:
        return _VOSK_MODEL

    with _VOSK_LOCK:
        if _VOSK_MODEL is not None:
            return _VOSK_MODEL

        import shutil
        import tempfile
        import urllib.request
        import zipfile
        from pathlib import Path

        try:
            from vosk import Model, SetLogLevel

            SetLogLevel(-1)
        except Exception as exc:
            _VOSK_LAST_ERROR = f"import:{exc.__class__.__name__}:{exc}"
            logger.warning("Vosk package unavailable (%s)", _VOSK_LAST_ERROR)
            return None

        for candidate in _resolve_vosk_cache_dirs():
            if (candidate / "am" / "final.mdl").is_file():
                try:
                    _VOSK_MODEL = Model(str(candidate))
                    _VOSK_LAST_ERROR = ""
                    return _VOSK_MODEL
                except Exception as exc:
                    _VOSK_LAST_ERROR = f"cache_load:{exc.__class__.__name__}:{exc}"
                    logger.warning("Failed loading cached Vosk model (%s): %s", candidate, exc)

        base_dir = Path(tempfile.gettempdir()) / "dinospeak_vosk"
        base_dir.mkdir(parents=True, exist_ok=True)
        target_dir = base_dir / _VOSK_MODEL_NAME
        zip_path = base_dir / f"{_VOSK_MODEL_NAME}.zip"
        stage_dir = base_dir / "_extract"

        errs: list[str] = []
        for url in _VOSK_MODEL_URLS:
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "DinoSpeak/1.0"})
                with urllib.request.urlopen(req, timeout=25) as resp, open(zip_path, "wb") as out:
                    shutil.copyfileobj(resp, out, length=256 * 1024)

                shutil.rmtree(stage_dir, ignore_errors=True)
                stage_dir.mkdir(parents=True, exist_ok=True)
                with zipfile.ZipFile(zip_path, "r") as zf:
                    for member in zf.infolist():
                        member_path = (stage_dir / member.filename).resolve()
                        if str(member_path).startswith(str(stage_dir.resolve())):
                            zf.extract(member, stage_dir)
                try:
                    zip_path.unlink(missing_ok=True)
                except Exception:
                    pass

                extracted_root = stage_dir / _VOSK_MODEL_NAME
                if (extracted_root / "am" / "final.mdl").is_file():
                    shutil.rmtree(target_dir, ignore_errors=True)
                    extracted_root.replace(target_dir)
                    shutil.rmtree(stage_dir, ignore_errors=True)
                    _VOSK_MODEL = Model(str(target_dir))
                    _VOSK_LAST_ERROR = ""
                    logger.info("Initialized Vosk fallback model at %s", target_dir)
                    return _VOSK_MODEL
                errs.append(f"missing_mdl:{url}")
            except Exception as exc:
                errs.append(f"{exc.__class__.__name__}:{exc}")
                logger.warning("Vosk model fetch from %s failed (%s: %s)", url, exc.__class__.__name__, exc)
        _VOSK_LAST_ERROR = " | ".join(errs)[:240]
        return None


def warmup_student_stt_engine(settings: Settings) -> dict[str, Any]:
    if settings.GEMINI_API_KEY:
        return {"ready": True, "engine": f"gemini:{settings.GEMINI_MODEL}"}
    model = _ensure_vosk_model()
    return {"ready": model is not None, "engine": "vosk-en-us", "detail": _VOSK_LAST_ERROR}


def _decode_pcm16_16khz_mono(audio_bytes: bytes, clean_mime: str) -> bytes | None:
    import io as _io
    import struct as _struct
    import wave as _wave

    pcm_bytes: bytes | None = None
    if clean_mime == "audio/wav":
        try:
            with _wave.open(_io.BytesIO(audio_bytes), "rb") as wf:
                if wf.getnchannels() == 1 and wf.getsampwidth() == 2 and wf.getframerate() == 16000:
                    pcm_bytes = wf.readframes(min(wf.getnframes(), 16000 * 60))
        except Exception:
            pcm_bytes = None

    if pcm_bytes is None and clean_mime in {"audio/wav", "audio/mpeg", "audio/flac", "audio/ogg"}:
        try:
            import miniaudio

            decoded = miniaudio.decode(
                audio_bytes,
                nchannels=1,
                sample_rate=16000,
                output_format=miniaudio.SampleFormat.SIGNED16,
            )
            pcm_bytes = bytes(decoded.samples)
        except Exception as exc:
            logger.warning("Miniaudio decode failed for %s (%d bytes): %s", clean_mime, len(audio_bytes), exc)
            pcm_bytes = None

    if pcm_bytes is None:
        return None

    sample_count = len(pcm_bytes) // 2
    if sample_count == 0:
        return _SILENT_PCM
    samples = _struct.unpack(f"<{sample_count}h", pcm_bytes[: sample_count * 2])
    if max((abs(s) for s in samples), default=0) < 64:
        return _SILENT_PCM
    return pcm_bytes[: sample_count * 2]


def _transcribe_with_vosk(audio_bytes: bytes, clean_mime: str) -> AudioTranscribeResponse | None:
    pcm = _decode_pcm16_16khz_mono(audio_bytes, clean_mime)
    if pcm == _SILENT_PCM:
        return AudioTranscribeResponse(
            transcript="",
            audible=False,
            status="silent",
            error_code="silent_audio",
            message="We couldn't hear any speech. Please speak clearly and try again!",
            engine_source="dinospeak-stt-check",
        )
    if pcm is None:
        return None

    model = _ensure_vosk_model()
    if model is None:
        return None

    try:
        from vosk import KaldiRecognizer

        rec = KaldiRecognizer(model, 16000)
        for offset in range(0, len(pcm), 8000):
            rec.AcceptWaveform(pcm[offset : offset + 8000])
        parsed = json.loads(rec.FinalResult() or "{}")
        txt = " ".join(str(parsed.get("text") or "").strip().split())
        if not txt:
            return AudioTranscribeResponse(
                transcript="",
                audible=False,
                status="silent",
                error_code="no_speech",
                message="No clear speech heard. Speak a little louder near your microphone!",
                engine_source="vosk-stt:small-en-us-0.15",
            )
        return AudioTranscribeResponse(
            transcript=txt[:1200],
            audible=True,
            status="ok",
            error_code="",
            message="",
            engine_source="vosk-stt:small-en-us-0.15",
        )
    except Exception as exc:
        logger.warning("Vosk transcription error: %s", exc)
        return None


def transcribe_student_audio_bytes(
    *,
    audio_bytes: bytes,
    mime_type: str,
    settings: Settings,
) -> AudioTranscribeResponse:
    """
    Free speech recognition using in-memory audio only (never stored to disk or DB).
    Uses Gemini Free Tier when configured, and falls back seamlessly to open-source Apache-2.0 Vosk + Miniaudio.
    Strictly returns verbatim spoken English words or empty transcript; never guesses or fakes expected answers.
    """
    if not audio_bytes or len(audio_bytes) < 700:
        return AudioTranscribeResponse(
            transcript="",
            audible=False,
            status="silent",
            error_code="empty_audio",
            message="We couldn't hear any speech. Please speak clearly and try again!",
            engine_source="dinospeak-stt-check",
        )

    import base64

    clean_mime = (mime_type or "audio/webm").split(";")[0].strip().lower()
    supported_mimes = {
        "audio/webm",
        "audio/mp4",
        "audio/aac",
        "audio/ogg",
        "audio/wav",
        "audio/wave",
        "audio/x-wav",
        "audio/mpeg",
        "audio/mp3",
        "audio/x-m4a",
        "audio/m4a",
        "audio/flac",
        "audio/3gpp",
        "video/webm",
        "video/mp4",
    }
    if clean_mime not in supported_mimes:
        clean_mime = "audio/webm"
    if clean_mime == "video/webm":
        clean_mime = "audio/webm"
    elif clean_mime in {"audio/x-m4a", "audio/m4a", "video/mp4"}:
        clean_mime = "audio/mp4"
    elif clean_mime in {"audio/wave", "audio/x-wav"}:
        clean_mime = "audio/wav"
    elif clean_mime == "audio/mp3":
        clean_mime = "audio/mpeg"

    # Fast local PCM silence guard before touching any external model
    if clean_mime in {"audio/wav", "audio/mpeg", "audio/flac"}:
        pcm_probe = _decode_pcm16_16khz_mono(audio_bytes, clean_mime)
        if pcm_probe == _SILENT_PCM:
            return AudioTranscribeResponse(
                transcript="",
                audible=False,
                status="silent",
                error_code="silent_audio",
                message="We couldn't hear any speech. Please speak clearly and try again!",
                engine_source="dinospeak-stt-check",
            )

    last_res: Any = None
    if settings.GEMINI_API_KEY:
        b64_audio = base64.b64encode(audio_bytes).decode("ascii")
        prompt = (
            "Listen carefully to this short student voice clip. "
            "Transcribe VERBATIM only the actual English words spoken by the student. "
            "Do NOT correct grammar, do NOT complete cut-off words, and do NOT guess expected answers. "
            "If the clip contains only silence, breathing, background noise, or unintelligible sound, set audible=false and transcript=''. "
            "NEVER output placeholder digits like '00', timestamps, or stage directions like '[silence]'. "
            'Return strict JSON: {"transcript": "<verbatim words or empty>", "audible": true/false}'
        )
        last_res = call_gemini_generate_content(
            api_key=settings.GEMINI_API_KEY,
            model=settings.GEMINI_MODEL,
            max_rpm=settings.GEMINI_MAX_RPM,
            payload={
                "contents": [
                    {
                        "parts": [
                            {"inline_data": {"mime_type": clean_mime, "data": b64_audio}},
                            {"text": prompt},
                        ]
                    }
                ],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.0, "maxOutputTokens": 256},
            },
            timeout=22.0,
        )
        if last_res.ok and last_res.text:
            try:
                parsed = parse_gemini_json(last_res.text)
                if isinstance(parsed, dict):
                    txt = " ".join(str(parsed.get("transcript") or "").strip().split())
                    audible = bool(parsed.get("audible", bool(txt)))
                    if re.fullmatch(r"(\[[^\]]*\]|\([^\)]*\)|0+|[^\w]+)", txt, re.IGNORECASE):
                        txt = ""
                    if not audible or not txt:
                        return AudioTranscribeResponse(
                            transcript="",
                            audible=False,
                            status="silent",
                            error_code="no_speech",
                            message="No clear speech heard. Speak a little louder near your microphone!",
                            engine_source=f"gemini-stt:{last_res.model_used or settings.GEMINI_MODEL}",
                        )
                    return AudioTranscribeResponse(
                        transcript=txt[:1200],
                        audible=True,
                        status="ok",
                        error_code="",
                        message="",
                        engine_source=f"gemini-stt:{last_res.model_used or settings.GEMINI_MODEL}",
                    )
            except Exception as parse_exc:
                logger.warning("Gemini STT JSON parse fallback (%s)", parse_exc.__class__.__name__)
        else:
            logger.warning(
                "Gemini STT failed (error_code=%s status_code=%s mime=%s bytes=%d): %s",
                last_res.error_code,
                last_res.status_code,
                clean_mime,
                len(audio_bytes),
                last_res.message,
            )
    else:
        logger.info(
            "GEMINI_API_KEY not configured in (%s); using keyless Vosk STT fallback.",
            settings.ENVIRONMENT,
        )

    vosk_res = _transcribe_with_vosk(audio_bytes, clean_mime)
    if vosk_res is not None:
        return vosk_res

    if last_res is None and not settings.GEMINI_API_KEY:
        return AudioTranscribeResponse(
            transcript="",
            audible=True,
            status="unavailable",
            error_code="missing_api_key",
            message="Couldn't check your voice right now. Let's try again!",
            engine_source="dinospeak-stt-unconfigured",
        )

    if last_res is not None and (last_res.error_code == "quota_exceeded" or last_res.status_code == 429):
        return AudioTranscribeResponse(
            transcript="",
            audible=True,
            status="quota_exceeded",
            error_code="quota_exceeded",
            message="Voice helper is resting right now. Wait a moment and tap Retry!",
            engine_source="dinospeak-stt-quota",
        )

    return AudioTranscribeResponse(
        transcript="",
        audible=True,
        status="unavailable",
        error_code=str(getattr(last_res, "error_code", "") or "stt_error"),
        message="Couldn't check your voice right now. Let's try again!",
        engine_source="dinospeak-stt-unavailable",
    )


def evaluate_pronunciation_word(
    *,
    db: Session,
    student_id: int,
    class_level: int,
    payload: PronunciationWordEvaluateRequest,
    settings: Settings,
) -> PronunciationWordEvaluateResponse:
    """Evaluate Pronunciation Practice locally using grounded speech verification and syllable guidance without burning Gemini quota."""
    return _evaluate_pronunciation_word_locally(
        target_word=payload.target_word,
        recognized_word=payload.recognized_word,
        phonetic=payload.phonetic,
        syllables=payload.syllables,
        pronunciation_tip=payload.pronunciation_tip,
        has_audio_recording=payload.has_audio_recording,
        language=payload.language,
    )


def grade_and_submit_module_round(
    *,
    db: Session,
    student_id: int,
    class_level: int,
    module_key: str,
    round_number: int,
    payload: ModuleRoundSubmitRequest,
    settings: Settings,
) -> ModuleRoundSubmitResponse:
    ensure_module_rounds_seeded(db)
    pub_rounds = _effective_rounds_for_student(db, module_key, class_level, published_only=True)
    round_map = {r.round_number: r for r in pub_rounds}
    round_obj = round_map.get(round_number)
    if round_obj is None:
        raise ValueError("NOT_FOUND_OR_UNPUBLISHED")

    rec_rows = db.execute(
        select(StudentModuleRoundRecord).where(
            StudentModuleRoundRecord.student_id == student_id,
            StudentModuleRoundRecord.module_key == module_key,
            StudentModuleRoundRecord.status == "completed",
        )
    ).scalars().all()
    highest_completed = max((r.round_number for r in rec_rows), default=0)
    if round_number > highest_completed + 1 and round_number > 1:
        raise PermissionError("ROUND_LOCKED")

    content = _select_content_for_class(round_obj, class_level)
    feedback_items: list[ModuleRoundItemFeedback] = []
    score_percent = 0
    coach_feedback = ""

    if module_key in {"grammar", "vocabulary", "reading", "listening"} or (
        module_key == "ai_tutor" and isinstance(content.get("items"), list) and len(content["items"]) > 0
    ):
        q_items = list(content.get("items") or [])
        if not q_items:
            score_percent = 100
        else:
            correct_cnt = 0
            for idx, q in enumerate(q_items):
                q_type = str(q.get("question_type") or "mcq")
                opts = list(q.get("options") or [])
                expected_idx = int(q.get("correct_option_index", -1))
                expected_str = opts[expected_idx] if 0 <= expected_idx < len(opts) else str(q.get("answer", ""))
                chosen_idx = payload.selected_indices[idx] if idx < len(payload.selected_indices) else -1
                submitted_str = (
                    opts[chosen_idx]
                    if 0 <= chosen_idx < len(opts)
                    else (payload.answers[idx] if idx < len(payload.answers) else "")
                )
                if q_type == "summary":
                    sub_words = _norm_words(submitted_str).split()
                    kws = [str(k).lower() for k in (q.get("keywords") or []) if str(k).strip()]
                    kw_hits = sum(1 for k in kws if k in _norm_words(submitted_str))
                    is_ok = len(sub_words) >= 6 and (kw_hits >= 1 or not kws)
                else:
                    accepted_list = [str(a) for a in (q.get("accepted_answers") or []) if str(a).strip()]
                    if expected_str and expected_str not in accepted_list:
                        accepted_list.append(expected_str)
                    is_ok = (expected_idx >= 0 and chosen_idx == expected_idx) or (
                        bool(submitted_str.strip())
                        and any(_norm_words(submitted_str) == _norm_words(acc) for acc in accepted_list)
                    )
                if is_ok:
                    correct_cnt += 1
                feedback_items.append(
                    ModuleRoundItemFeedback(
                        index=idx,
                        correct=is_ok,
                        submitted=submitted_str or "(no answer)",
                        expected=expected_str,
                        explanation=str(q.get("explanation") or ""),
                    )
                )
            score_percent = int(round((correct_cnt / len(q_items)) * 100))

    elif module_key == "word_games":
        w_items = list(content.get("items") or [])
        correct_cnt = 0
        for idx, item in enumerate(w_items):
            expected_w = str(item.get("word") or "").strip().upper()
            sub_w = (payload.answers[idx] if idx < len(payload.answers) else "").strip().upper()
            is_ok = bool(expected_w and sub_w == expected_w)
            if is_ok:
                correct_cnt += 1
            feedback_items.append(
                ModuleRoundItemFeedback(
                    index=idx,
                    correct=is_ok,
                    submitted=sub_w or "(blank)",
                    expected=expected_w,
                    explanation=str(item.get("hint") or ""),
                )
            )
        score_percent = int(round((correct_cnt / max(1, len(w_items))) * 100))

    elif module_key == "english_games":
        s_items = list(content.get("items") or [])
        correct_cnt = 0
        for idx, item in enumerate(s_items):
            expected_s = str(item.get("correct_sentence") or "").strip()
            sub_s = (payload.answers[idx] if idx < len(payload.answers) else "").strip()
            is_ok = _norm_words(sub_s) == _norm_words(expected_s) and bool(expected_s)
            if is_ok:
                correct_cnt += 1
            feedback_items.append(
                ModuleRoundItemFeedback(
                    index=idx,
                    correct=is_ok,
                    submitted=sub_s or "(blank)",
                    expected=expected_s,
                    explanation=str(item.get("hint") or ""),
                )
            )
        score_percent = int(round((correct_cnt / max(1, len(s_items))) * 100))

    elif module_key == "speaking" and isinstance(content.get("items"), list) and len(content["items"]) > 0:
        sp_items = list(content.get("items") or [])
        item_scores: list[int] = []
        for idx, item in enumerate(sp_items):
            ans_str = (payload.answers[idx] if idx < len(payload.answers) else "").strip()
            if not ans_str and idx == 0 and payload.spoken_text.strip():
                ans_str = payload.spoken_text.strip()
            ev = _evaluate_speaking_locally(
                spoken_text=ans_str,
                example_sentence=str(item.get("example_sentence") or content.get("sample_answer") or ""),
                keywords=list(item.get("keywords") or content.get("keywords") or []),
                class_level=class_level,
            )
            item_scores.append(ev.score_percent)
            feedback_items.append(
                ModuleRoundItemFeedback(
                    index=idx,
                    correct=ev.score_percent >= round_obj.min_pass_score,
                    submitted=ans_str or "(no response recorded)",
                    expected=ev.corrected_sentence or str(item.get("example_sentence") or ""),
                    explanation=f"{' '.join(ev.feedback_points)} | Tip: {ev.grammar_tip}",
                )
            )
        score_percent = int(round(sum(item_scores) / max(1, len(item_scores))))
        coach_feedback = (
            f"Wonderful spoken English across all {len(sp_items)} exercises! Clear, natural sentences."
            if score_percent >= round_obj.min_pass_score
            else "Try answering every speaking exercise with complete sentences and clear topic words!"
        )

    elif module_key == "pronunciation" and isinstance(content.get("items"), list) and len(content["items"]) > 0:
        pr_items = list(content.get("items") or [])
        item_scores: list[int] = []
        for idx, item in enumerate(pr_items):
            target_w = str(item.get("word") or content.get("target_text") or "").strip()
            ans_str = (payload.answers[idx] if idx < len(payload.answers) else "").strip()
            if not ans_str and idx == 0 and payload.spoken_text.strip():
                ans_str = payload.spoken_text.strip()
            has_audio_marker = ans_str == "__AUDIO_RECORDED__"
            ev = _evaluate_pronunciation_word_locally(
                target_word=target_w,
                recognized_word="" if has_audio_marker else ans_str,
                phonetic=str(item.get("phonetic") or ""),
                syllables=str(item.get("syllables") or ""),
                pronunciation_tip=str(item.get("pronunciation_tip") or ""),
                has_audio_recording=has_audio_marker,
            )
            item_score = (
                100
                if ev.match_status == "exact"
                else 82
                if ev.match_status == "close"
                else 0
            )
            item_scores.append(item_score)
            feedback_items.append(
                ModuleRoundItemFeedback(
                    index=idx,
                    correct=ev.matched,
                    submitted=ev.recognized_word or "(not recorded)",
                    expected=target_w,
                    explanation=f"{ev.headline} {ev.pronunciation_guidance}",
                )
            )
        score_percent = int(round(sum(item_scores) / max(1, len(item_scores))))
        coach_feedback = (
            f"Clear pronunciation across {sum(1 for f in feedback_items if f.correct)} / {len(pr_items)} words!"
            if score_percent >= round_obj.min_pass_score
            else "Listen carefully to each word and practice saying all syllables cleanly to pass Round 60%+!"
        )

    else:
        # ai_tutor, legacy speaking, legacy pronunciation: honest similarity + keyword rubric
        spoken = (payload.spoken_text or (payload.answers[0] if payload.answers else "")).strip()
        target = str(content.get("target_text") or content.get("sample_answer") or round_obj.audio_text or "").strip()
        if not spoken:
            score_percent = 0
            coach_feedback = "Speak into the microphone or type your response before submitting."
        elif module_key == "pronunciation":
            ratio = SequenceMatcher(None, _norm_words(spoken), _norm_words(target)).ratio()
            score_percent = max(0, min(100, int(round(ratio * 100))))
            coach_feedback = (
                "Crystal-clear speech match! Great rhythm!"
                if score_percent >= 85
                else "Good effort! Compare your words against Dino's model sentence and try once more."
            )
        else:
            kws = [str(k).lower() for k in (content.get("keywords") or []) if str(k).strip()]
            spoken_words = _norm_words(spoken).split()
            kw_hits = sum(1 for k in kws if k in _norm_words(spoken))
            sim = SequenceMatcher(None, _norm_words(spoken), _norm_words(target)).ratio() if target else 0.7
            len_bonus = min(40, len(spoken_words) * 6)
            kw_score = int((kw_hits / max(1, len(kws))) * 35) if kws else 25
            score_percent = max(15, min(100, int(round(len_bonus + kw_score + sim * 25))))
            coach_feedback = (
                "Great spoken English! Your sentence expresses clear ideas naturally."
                if score_percent >= round_obj.min_pass_score
                else "Try using a complete English sentence with more detail from Dino's hint!"
            )

        feedback_items.append(
            ModuleRoundItemFeedback(
                index=0,
                correct=score_percent >= round_obj.min_pass_score,
                submitted=spoken or "(no speech recorded)",
                expected=target,
                explanation=coach_feedback or str(round_obj.explanation or ""),
            )
        )

    passed = score_percent >= round_obj.min_pass_score
    stars = 3 if score_percent >= 90 else 2 if score_percent >= 75 else 1 if passed else 0

    existing_rec = db.execute(
        select(StudentModuleRoundRecord).where(
            StudentModuleRoundRecord.student_id == student_id,
            StudentModuleRoundRecord.module_key == module_key,
            StudentModuleRoundRecord.class_scope == round_obj.class_scope,
            StudentModuleRoundRecord.round_number == round_number,
        )
    ).scalar_one_or_none()

    xp_earned = 0
    coins_earned = 0
    now = datetime.now(timezone.utc)
    if existing_rec is None:
        if passed:
            xp_earned = round_obj.xp_reward
            coins_earned = round_obj.coins_reward
        existing_rec = StudentModuleRoundRecord(
            student_id=student_id,
            module_key=module_key,
            class_scope=round_obj.class_scope,
            round_number=round_number,
            status="completed" if passed else "in_progress",
            best_score_percent=score_percent,
            latest_score_percent=score_percent,
            attempts_count=1,
            stars_earned=stars,
            xp_awarded=xp_earned,
            coins_awarded=coins_earned,
            first_completed_at=now if passed else None,
        )
        db.add(existing_rec)
    else:
        existing_rec.attempts_count += 1
        existing_rec.latest_score_percent = score_percent
        existing_rec.best_score_percent = max(existing_rec.best_score_percent, score_percent)
        existing_rec.stars_earned = max(existing_rec.stars_earned, stars)
        if passed:
            if existing_rec.status != "completed":
                existing_rec.status = "completed"
                existing_rec.first_completed_at = existing_rec.first_completed_at or now
            if existing_rec.xp_awarded == 0:
                xp_earned = round_obj.xp_reward
                existing_rec.xp_awarded = xp_earned
            if existing_rec.coins_awarded == 0:
                coins_earned = round_obj.coins_reward
                existing_rec.coins_awarded = coins_earned

    db.flush()
    progress, _, _ = sync_student_rewards_and_progress(db, student_id, class_level)
    db.commit()

    next_unlocked = round_number + 1 if (passed and (round_number + 1) in round_map) else None
    msg = (
        coach_feedback
        or (
            f"Roar-some! Round {round_number} complete with {score_percent}% (+{xp_earned} XP, +{coins_earned} Dino Coins)!"
            if passed and (xp_earned > 0 or coins_earned > 0)
            else f"Round {round_number} replayed cleanly with {score_percent}% ({stars} stars)!"
            if passed
            else f"Scored {score_percent}%. Reach {round_obj.min_pass_score}% to unlock Round {round_number + 1} — try again!"
        )
    )

    return ModuleRoundSubmitResponse(
        module_key=module_key,
        round_number=round_number,
        passed=passed,
        score_percent=score_percent,
        stars_earned=stars,
        xp_earned=xp_earned,
        coins_earned=coins_earned,
        next_round_unlocked=next_unlocked,
        feedback_message=msg,
        item_feedback=feedback_items,
        coins_balance=progress.coins_balance,
        total_xp=progress.total_xp,
        streak_days=progress.streak_days,
    )


_AI_COACH_CACHE: dict[tuple[Any, ...], ModuleAICoachResponse] = {}


class _GeminiModuleCoachPayload(_PydanticBaseModel):
    hint_text: str = _PydanticField(..., min_length=3)
    explanation_en: str = _PydanticField(..., min_length=3)
    explanation_ta: str = _PydanticField(..., min_length=3)
    improved_answer: str = _PydanticField(default="")


def run_module_ai_coach(
    *,
    db: Session,
    class_level: int,
    module_key: str,
    payload: ModuleAICoachRequest,
    settings: Settings,
) -> ModuleAICoachResponse:
    """Provide class-adapted bilingual AI Hint, Explanation, Grammar Improvement, or Summary Feedback with cache & fallback."""
    ensure_module_rounds_seeded(db)
    band = class_band_for_level(class_level)
    cacheable = payload.action in {"hint", "explain"} and not payload.student_answer.strip()
    cache_key = (
        module_key,
        payload.round_number,
        payload.question_index,
        payload.action,
        band,
        payload.language,
    )
    if cacheable and cache_key in _AI_COACH_CACHE:
        cached = _AI_COACH_CACHE[cache_key]
        return ModuleAICoachResponse(
            action=cached.action,
            hint_text=cached.hint_text,
            explanation_en=cached.explanation_en,
            explanation_ta=cached.explanation_ta,
            improved_answer=cached.improved_answer,
            is_ai_available=cached.is_ai_available,
            engine_source=f"{cached.engine_source}:cached" if "cached" not in cached.engine_source else cached.engine_source,
        )

    # Pull ground-truth catalog metadata from DB for the question so we never hallucinate unrelated facts
    pub_rounds = _effective_rounds_for_student(db, module_key, class_level, published_only=True)
    target_round = next((r for r in pub_rounds if r.round_number == payload.round_number), None)
    q_meta: dict[str, Any] = {}
    passage_str = payload.passage_text.strip()
    if target_round:
        content = _select_content_for_class(target_round, class_level)
        if not passage_str and isinstance(content.get("passage"), str):
            passage_str = str(content["passage"])
        items = content.get("items")
        if isinstance(items, list) and 0 <= payload.question_index < len(items):
            q_meta = dict(items[payload.question_index])

    catalog_hint = str(q_meta.get("hint") or target_round.explanation if target_round else "Read each clue carefully.")
    catalog_exp_en = str(q_meta.get("explanation") or (target_round.explanation if target_round else ""))
    catalog_exp_ta = str(q_meta.get("tamil_explanation") or catalog_exp_en)
    expected_ans = payload.expected_answer or str(q_meta.get("answer") or "")
    student_ans = " ".join(payload.student_answer.strip().split())

    # Build deterministic local coach response first
    improved_local = expected_ans
    if module_key == "reading" and payload.action == "summary_feedback":
        sub_words = _norm_words(student_ans).split()
        kws = [str(k).lower() for k in (q_meta.get("keywords") or []) if str(k).strip()]
        hits = [k for k in kws if k in _norm_words(student_ans)]
        if len(sub_words) >= 6 and (hits or not kws):
            catalog_exp_en = (
                f"Good passage summary ({len(sub_words)} words)! You captured key ideas"
                + (f": {', '.join(hits[:3])}." if hits else ".")
            )
            catalog_exp_ta = f"நல்ல சுருக்கம் ({len(sub_words)} சொற்கள்)! பகுதியின் முக்கியக் கருத்துகளைச் சரியாக எழுதியுள்ளீர்கள்."
        else:
            catalog_exp_en = (
                f"Your summary has {len(sub_words)} words. Aim for at least 6 words mentioning core events from the passage"
                + (f" such as {', '.join(kws[:3])}." if kws else ".")
            )
            catalog_exp_ta = "குறைந்தது 6 சொற்களுக்கு மேல் பகுதியின் முக்கியச் சொற்களைப் பயன்படுத்திச் சுருக்கம் எழுதுங்கள்."
    elif module_key == "vocabulary" and q_meta:
        w = str(q_meta.get("word") or payload.word or "")
        syn = ", ".join(q_meta.get("synonyms") or [])
        ant = ", ".join(q_meta.get("antonyms") or [])
        mta = str(q_meta.get("meaning_ta") or "")
        ex = str(q_meta.get("example_sentence") or "")
        if w:
            details = []
            if syn:
                details.append(f"Synonyms: {syn}")
            if ant:
                details.append(f"Antonyms: {ant}")
            if ex:
                details.append(f"Example: {ex}")
            improved_local = " | ".join(details) if details else expected_ans
            if mta:
                catalog_exp_ta = f"{w} ({mta}) — {catalog_exp_ta}"

    local_resp = ModuleAICoachResponse(
        action=payload.action,
        hint_text=catalog_hint or "Focus carefully on context and sentence clues.",
        explanation_en=catalog_exp_en or f"Expected answer: {expected_ans}",
        explanation_ta=catalog_exp_ta or f"சரியான விடை: {expected_ans}",
        improved_answer=improved_local,
        is_ai_available=False,
        engine_source="dinospeak-local-coach",
    )

    # Hints and predefined question explanations ALWAYS resolve locally (never spend Gemini quota on Hints or static MCQ answers).
    if payload.action in {"hint", "explain"} or not settings.GEMINI_API_KEY:
        return local_resp

    module_focus = {
        "grammar": "grammar rule, tense/agreement correction, and clear improved sentence example",
        "vocabulary": "word meaning, natural context example, and synonym/antonym relationship",
        "reading": "passage-grounded comprehension clue or summary improvement (ONLY using facts present in the passage!)",
    }.get(module_key, "clear English guidance")

    prompt = (
        f"You are DinoSpeak's AI Coach helping a Class {class_level} student in '{module_key}'.\n"
        f"Requested action: {payload.action}.\n"
        f"Focus on: {module_focus}.\n"
        "Never include student personal details. Never invent facts outside the provided passage or question.\n"
        f"Question: {payload.question_text or q_meta.get('question', '')}\n"
        + (f"Passage:\n{passage_str}\n" if passage_str else "")
        + (f"Word: {payload.word or q_meta.get('word', '')}\n" if (payload.word or q_meta.get("word")) else "")
        + (f"Student Answer: {student_ans}\n" if student_ans else "")
        + (f"Verified Reference Answer: {expected_ans}\n" if payload.action != "hint" and expected_ans else "")
        + "\nReturn strict JSON with keys:\n"
        '- "hint_text": helpful gentle hint WITHOUT giving away the answer if action is hint\n'
        '- "explanation_en": crisp 1-2 sentence English explanation appropriate for Class ' + str(class_level) + "\n"
        '- "explanation_ta": crisp natural Tamil (தமிழ்) translation/explanation\n'
        '- "improved_answer": refined sentence example, word usage tip, or concise summary note'
    )
    res = call_gemini_generate_content(
        api_key=settings.GEMINI_API_KEY,
        model=settings.GEMINI_MODEL,
        max_rpm=settings.GEMINI_MAX_RPM,
        payload={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.25},
        },
        timeout=15.0,
    )
    if res.ok and res.text:
        try:
            parsed = _GeminiModuleCoachPayload.model_validate(parse_gemini_json(res.text))
            resolved = res.model_used or settings.GEMINI_MODEL
            ai_resp = ModuleAICoachResponse(
                action=payload.action,
                hint_text=parsed.hint_text,
                explanation_en=parsed.explanation_en,
                explanation_ta=parsed.explanation_ta,
                improved_answer=parsed.improved_answer or improved_local,
                is_ai_available=True,
                engine_source=f"gemini:{resolved}",
            )
            if cacheable:
                _AI_COACH_CACHE[cache_key] = ai_resp
            return ai_resp
        except Exception:
            pass
    return local_resp
