from dataclasses import dataclass
from difflib import SequenceMatcher
import json
import logging
import re

from pydantic import BaseModel, Field

from app.core.config import Settings
from app.services.gemini_client import call_gemini_generate_content, parse_gemini_json

logger = logging.getLogger("dinospeak.speaking_ai")

NON_WORD_RE = re.compile(r"[^a-z0-9\s]")
SPACE_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class PronunciationPrompt:
    id: str
    title: str
    target_text: str
    phonetic_tip: str
    grade_band: str


@dataclass(frozen=True)
class ListeningExercise:
    id: str
    title: str
    audio_story: str
    question: str
    options: tuple[str, str, str, str]
    correct_option_index: int
    accepted_keywords: tuple[str, ...]
    explanation: str
    grade_band: str


@dataclass(frozen=True)
class ConversationScenario:
    id: str
    title: str
    description: str
    opening_message: str
    follow_up_prompts: tuple[str, ...]
    helpful_keywords: tuple[str, ...]
    grade_band: str


PRONUNCIATION_PROMPTS: tuple[PronunciationPrompt, ...] = (
    PronunciationPrompt(
        id="pron-g1-hello",
        title="Friendly Morning Greeting",
        target_text="Good morning! My name is Dino and I love reading.",
        phonetic_tip="Say 'mor-ning' clearly and pause slightly after 'Good morning!'.",
        grade_band="1-4",
    ),
    PronunciationPrompt(
        id="pron-g1-animals",
        title="Green Dinosaur Friend",
        target_text="The happy green dinosaur jumps over the sunny hill.",
        phonetic_tip="Stress 'hap-py', 'di-no-saur', and 'sun-ny' gently.",
        grade_band="1-4",
    ),
    PronunciationPrompt(
        id="pron-g5-library",
        title="Asking Politely in Class",
        target_text="Excuse me, could you please help me find the science book?",
        phonetic_tip="Keep 'Excuse me' smooth and raise your tone slightly at the end of the question.",
        grade_band="5-8",
    ),
    PronunciationPrompt(
        id="pron-g5-nature",
        title="Plants and Sunlight",
        target_text="Green leaves absorb sunlight to prepare fresh food for the plant.",
        phonetic_tip="Pronounce 'ab-sorb' and 'pre-pare' clearly without rushing.",
        grade_band="5-8",
    ),
    PronunciationPrompt(
        id="pron-g9-presentation",
        title="Clear Study Summary",
        target_text="Effective communication helps students share ideas clearly and listen carefully.",
        phonetic_tip="Break 'com-mu-ni-ca-tion' into steady syllables and pronounce the final 'ly' in 'clearly'.",
        grade_band="9-12",
    ),
    PronunciationPrompt(
        id="pron-g9-science",
        title="Explaining an Experiment",
        target_text="We observed the results carefully before drawing our final conclusion.",
        phonetic_tip="Articulate 'ob-served' and 'con-clu-sion' cleanly.",
        grade_band="9-12",
    ),
)

LISTENING_EXERCISES: tuple[ListeningExercise, ...] = (
    ListeningExercise(
        id="list-g1-picnic",
        title="Dino's Fruit Picnic",
        audio_story=(
            "On Sunday morning, little Dino packed three red apples and two sweet bananas "
            "into a blue basket. He walked to the park to share his healthy picnic with his friend Mia."
        ),
        question="What did Dino pack inside his blue basket?",
        options=(
            "Three red apples and two bananas",
            "Four chocolate cakes and milk",
            "Two green toys and a ball",
            "Five pencils and a notebook",
        ),
        correct_option_index=0,
        accepted_keywords=("apple", "banana", "fruit"),
        explanation="Dino packed three red apples and two sweet bananas into his blue basket.",
        grade_band="1-4",
    ),
    ListeningExercise(
        id="list-g5-water",
        title="The Water Cycle Story",
        audio_story=(
            "Warm sunlight heats water in rivers and oceans, turning it into invisible water vapor "
            "that rises into the sky. High in the cool air, the vapor forms fluffy clouds, and soon "
            "raindrops fall back to water our gardens and forests."
        ),
        question="What turns river and ocean water into water vapor?",
        options=(
            "Freezing winter snow",
            "Warm sunlight",
            "Heavy underground rocks",
            "Loud ocean waves",
        ),
        correct_option_index=1,
        accepted_keywords=("sunlight", "sun", "heat"),
        explanation="Warm sunlight heats the water so it rises as invisible water vapor.",
        grade_band="5-8",
    ),
    ListeningExercise(
        id="list-g9-habits",
        title="Smart Study Habits",
        audio_story=(
            "Research shows that taking short five-minute breaks after twenty-five minutes of focused "
            "reading helps students remember concepts longer. Writing brief summary notes in your own "
            "words also strengthens memory far better than rereading a page silently."
        ),
        question="According to the passage, what strengthens memory better than silent rereading?",
        options=(
            "Skipping sleep before an exam",
            "Reading without any breaks for five hours",
            "Writing brief summary notes in your own words",
            "Memorizing page numbers only",
        ),
        correct_option_index=2,
        accepted_keywords=("summary", "notes", "own words", "write"),
        explanation="Writing brief summary notes in your own words strengthens memory better than silent rereading.",
        grade_band="9-12",
    ),
)

CONVERSATION_SCENARIOS: tuple[ConversationScenario, ...] = (
    ConversationScenario(
        id="conv-intro",
        title="Introduce Yourself to Dino",
        description="Practice friendly greetings and talking about your favourite subject or hobby.",
        opening_message=(
            "Hi there! I am Dino, your English speaking buddy. What is your favourite subject "
            "or hobby, and why do you enjoy it?"
        ),
        follow_up_prompts=(
            "That sounds wonderful! When do you usually practice or study that?",
            "Who helps you or shares this activity with you?",
            "Can you tell me one fun fact or new word you learned recently?",
        ),
        helpful_keywords=("like", "love", "enjoy", "favourite", "favorite", "because", "study", "play", "read"),
        grade_band="1-12",
    ),
    ConversationScenario(
        id="conv-library",
        title="At the School Library",
        description="Practice polite requests when borrowing a book or asking for help.",
        opening_message=(
            "Welcome to the DinoSpeak School Library! Hello, I am the librarian today. "
            "What kind of book would you like to borrow?"
        ),
        follow_up_prompts=(
            "Great choice! Would you like an easy picture book or a science chapter book?",
            "Please remember to return it next Monday. How many days would you like to keep it?",
            "Is there any other topic you want to explore today?",
        ),
        helpful_keywords=("please", "thank", "book", "read", "science", "story", "english", "borrow", "would"),
        grade_band="1-12",
    ),
    ConversationScenario(
        id="conv-daily-routine",
        title="My Daily Routine",
        description="Practice describing your morning, school day, and evening activities clearly.",
        opening_message=(
            "Good day, friend! Let's practice talking about our daily routine. "
            "What is the first thing you do after waking up in the morning?"
        ),
        follow_up_prompts=(
            "Nice habit! What do you enjoy eating for breakfast before school?",
            "What is your favourite part of the school day?",
            "What helps you relax or learn in the evening?",
        ),
        helpful_keywords=("wake", "morning", "brush", "breakfast", "school", "study", "evening", "sleep"),
        grade_band="1-12",
    ),
)


class ConversationTurnAI(BaseModel):
    dino_reply: str = Field(..., min_length=5)
    gentle_tip: str = Field(..., min_length=5)
    clarity_score: int = Field(..., ge=0, le=100)


def _normalize_words(text: str) -> list[str]:
    cleaned = NON_WORD_RE.sub(" ", text.lower())
    cleaned = SPACE_RE.sub(" ", cleaned).strip()
    return cleaned.split() if cleaned else []


def _grade_band_matches(band: str, class_level: int) -> bool:
    if band == "1-12":
        return True
    low, high = (int(x) for x in band.split("-"))
    return low <= class_level <= high


def get_prompts_for_class(class_level: int) -> list[PronunciationPrompt]:
    matched = [p for p in PRONUNCIATION_PROMPTS if _grade_band_matches(p.grade_band, class_level)]
    return matched or list(PRONUNCIATION_PROMPTS)


def get_listening_for_class(class_level: int) -> list[ListeningExercise]:
    matched = [e for e in LISTENING_EXERCISES if _grade_band_matches(e.grade_band, class_level)]
    return matched or list(LISTENING_EXERCISES)


def get_scenarios_for_class(class_level: int) -> list[ConversationScenario]:
    return [s for s in CONVERSATION_SCENARIOS if _grade_band_matches(s.grade_band, class_level)]


def evaluate_pronunciation(target_text: str, spoken_text: str) -> dict:
    """Compare spoken/typed text against target English sentence with clear feedback."""
    target_words = _normalize_words(target_text)
    spoken_words = _normalize_words(spoken_text)

    if not spoken_words:
        return {
            "accuracy_score": 0,
            "stars_earned": 1,
            "matched_words": [],
            "words_to_practice": target_words,
            "feedback": "I did not hear any words yet. Try speaking slowly or type the sentence!",
        }

    spoken_set = set(spoken_words)
    matched_words = [w for w in target_words if w in spoken_set]
    words_to_practice = [w for w in target_words if w not in spoken_set]

    word_recall = (len(matched_words) / len(target_words)) if target_words else 0.0
    seq_ratio = SequenceMatcher(
        None, " ".join(target_words), " ".join(spoken_words)
    ).ratio()
    accuracy_score = round(((word_recall * 0.6) + (seq_ratio * 0.4)) * 100)
    accuracy_score = max(0, min(100, accuracy_score))

    stars_earned = 3 if accuracy_score >= 85 else (2 if accuracy_score >= 60 else 1)

    if accuracy_score >= 85:
        feedback = (
            f"Roar-some pronunciation! You spoke {len(matched_words)} of "
            f"{len(target_words)} words clearly ({accuracy_score}%)."
        )
    elif accuracy_score >= 60:
        practice_str = ", ".join(words_to_practice[:4])
        feedback = (
            f"Good effort! You matched {len(matched_words)} of {len(target_words)} words. "
            f"Try practicing: {practice_str}."
        )
    else:
        practice_str = ", ".join(words_to_practice[:5])
        feedback = (
            f"Keep practicing! Listen to Dino at slow speed and focus on: {practice_str}."
        )

    return {
        "accuracy_score": accuracy_score,
        "stars_earned": stars_earned,
        "matched_words": matched_words,
        "words_to_practice": words_to_practice,
        "feedback": feedback,
    }


def evaluate_pronunciation_with_ai(
    target_text: str,
    spoken_text: str,
    *,
    class_level: int = 5,
    settings: Settings | None = None,
    language: str = "en",
) -> tuple[dict, str]:
    """Score pronunciation objectively, then optionally enrich coaching tip with Free-Tier Gemini."""
    base = evaluate_pronunciation(target_text, spoken_text)
    if not settings or not settings.GEMINI_API_KEY or not _normalize_words(spoken_text):
        return base, "dinospeak-speaking-v1"

    lang_hint = (
        "Provide 1 encouraging English sentence plus a short Tamil (தமிழ்) pronunciation tip."
        if language == "ta"
        else "Provide 1-2 short, encouraging English pronunciation coaching sentences."
    )
    prompt = (
        f"You are Leo, an encouraging English pronunciation coach for a Class {class_level} student.\n"
        f"{lang_hint}\n"
        "Never ask for or repeat personal details.\n"
        f"Target sentence: {target_text}\n"
        f"Spoken words matched: {len(base['matched_words'])}, "
        f"Words to practice: {', '.join(base['words_to_practice'][:5]) or 'none'}, "
        f"Score: {base['accuracy_score']}%.\n"
        'Return JSON: {"feedback": "<short coaching tip>"}'
    )
    result = call_gemini_generate_content(
        api_key=settings.GEMINI_API_KEY,
        model=settings.GEMINI_MODEL,
        max_rpm=settings.GEMINI_MAX_RPM,
        payload={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.35,
            },
        },
        timeout=15.0,
    )
    if result.ok and result.text:
        try:
            parsed = parse_gemini_json(result.text)
            if isinstance(parsed, dict) and isinstance(parsed.get("feedback"), str) and parsed["feedback"].strip():
                base["feedback"] = parsed["feedback"].strip()[:400]
                return base, f"gemini:{result.model_used or settings.GEMINI_MODEL}"
        except Exception as exc:
            logger.warning("Gemini pronunciation tip parse error (%s)", exc.__class__.__name__)
    return base, "dinospeak-speaking-v1"


def evaluate_listening_response(
    exercise: ListeningExercise,
    *,
    selected_option_index: int | None,
    spoken_or_typed_answer: str | None,
) -> dict:
    """Score either MCQ selection or voice/text answer for a listening exercise."""
    if selected_option_index is not None:
        is_correct = selected_option_index == exercise.correct_option_index
        score = 100 if is_correct else 35
        stars = 3 if is_correct else 1
        feedback = (
            f"Great listening! {exercise.explanation}"
            if is_correct
            else f"Nice try! Listen once more. {exercise.explanation}"
        )
        return {
            "is_correct": is_correct,
            "accuracy_score": score,
            "stars_earned": stars,
            "spoken_summary": exercise.options[selected_option_index],
            "feedback": feedback,
        }

    answer_text = (spoken_or_typed_answer or "").strip()
    lower = answer_text.lower()
    matched_kw = [kw for kw in exercise.accepted_keywords if kw in lower]
    ratio = len(matched_kw) / max(1, len(exercise.accepted_keywords))
    is_correct = len(matched_kw) >= 1 and len(answer_text) >= 3
    score = min(100, max(30, round(40 + ratio * 60))) if is_correct else 25
    stars = 3 if score >= 85 else (2 if score >= 60 else 1)
    feedback = (
        f"Well understood! {exercise.explanation}"
        if is_correct
        else f"Good attempt! Listen again carefully. {exercise.explanation}"
    )
    return {
        "is_correct": is_correct,
        "accuracy_score": score,
        "stars_earned": stars,
        "spoken_summary": answer_text,
        "feedback": feedback,
    }


def _build_local_conversation_turn(
    *,
    scenario: ConversationScenario,
    student_message: str,
    turn_index: int,
    class_level: int,
) -> ConversationTurnAI:
    cleaned = " ".join(student_message.strip().split())
    lower = cleaned.lower()
    words = _normalize_words(cleaned)
    word_count = len(words)

    score = 60
    tips: list[str] = []

    # Grammar correction checks
    if " i " in f" {cleaned} ":
        tips.append("Grammar check: Always capitalize 'I' when talking about yourself.")
        score -= 5
    elif re.search(r"\b(she|he|it)\s+(go|come|like|play|have)\b", lower):
        tips.append("Grammar check: Singular he/she/it uses 'goes', 'comes', 'likes', or 'has' in present tense.")
        score -= 5
    elif re.search(r"\b(he|she|it)\s+don't\b", lower):
        tips.append("Grammar check: Use \"doesn't\" with he/she/it (e.g., \"He doesn't know\").")
        score -= 5
    elif re.search(r"\byesterday\b.*\b(go|come|see|eat)\b", lower):
        tips.append("Grammar check: With 'yesterday', use past forms like 'went', 'came', 'saw', or 'ate'.")
        score -= 5

    if word_count >= 5:
        score += 20
    elif word_count >= 3:
        score += 10
    else:
        tips.append("Sentence formation: Try writing a complete 5+ word sentence with Subject + Verb + Object.")

    if any(kw in words for kw in scenario.helpful_keywords):
        score += 12
    else:
        tips.append(
            f"Vocabulary tip: You can enrich this reply using '{scenario.helpful_keywords[0]}' or '{scenario.helpful_keywords[1]}'."
        )

    if cleaned and cleaned[0].isupper() and cleaned[-1] in ".!?":
        score += 8
    else:
        tips.append("Sentence polish: Start with a capital letter and end with '.', '!', or '?'.")

    score = max(45, min(100, score))
    gentle_tip = " | ".join(tips[:2]) if tips else "Excellent grammar, vocabulary, and complete sentence formation!"

    follow_up = scenario.follow_up_prompts[turn_index % len(scenario.follow_up_prompts)]
    vocab_hint = f" (New word idea: '{scenario.helpful_keywords[turn_index % len(scenario.helpful_keywords)]}')"
    if class_level <= 4:
        dino_reply = f"Great sentence, friend! {follow_up}{vocab_hint}"
    else:
        dino_reply = f"Well expressed! {follow_up}{vocab_hint}"

    return ConversationTurnAI(
        dino_reply=dino_reply,
        gentle_tip=gentle_tip,
        clarity_score=score,
    )


def generate_conversation_turn(
    *,
    scenario: ConversationScenario,
    student_message: str,
    turn_index: int,
    class_level: int,
    recent_history: list[dict[str, str]],
    settings: Settings,
    language: str = "en",
) -> tuple[ConversationTurnAI, str]:
    """Generate Dino's conversational reply using Gemini if configured, else built-in tutor."""
    if settings.GEMINI_API_KEY:
        history_text = "\n".join(
            f"{m['role']}: {m['text']}" for m in recent_history[-6:]
        )
        lang_instruction = (
            "Write `dino_reply` in simple English and include a helpful Tamil (தமிழ்) explanation in `gentle_tip`."
            if language == "ta"
            else "Keep your reply and gentle tip in warm, simple English."
        )
        prompt = (
            f"You are DinoSpeak's AI English Tutor helping a Class {class_level} student.\n"
            f"Scenario: {scenario.title} ({scenario.description}).\n"
            f"{lang_instruction}\n"
            "Do not request or include any student personal information.\n"
            "Provide:\n"
            "- Grammar correction if there is any tense, agreement, or punctuation mistake\n"
            "- One clear vocabulary explanation or better word choice\n"
            "- A model improved sentence example plus 1 engaging follow-up question tailored to Class 1-12.\n"
            "Return JSON with keys:\n"
            '- "dino_reply": warm tutor answer + follow-up question\n'
            '- "gentle_tip": Grammar correction + Vocabulary explanation + Sentence formation tip\n'
            '- "clarity_score": integer 0-100 rating grammar and sentence completeness\n\n'
            f"Recent chat:\n{history_text}\nStudent just said: {student_message}"
        )
        result = call_gemini_generate_content(
            api_key=settings.GEMINI_API_KEY,
            model=settings.GEMINI_MODEL,
            max_rpm=settings.GEMINI_MAX_RPM,
            payload={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "temperature": 0.4,
                },
            },
            timeout=20.0,
        )
        if result.ok and result.text:
            try:
                parsed = ConversationTurnAI.model_validate(parse_gemini_json(result.text))
                resolved_model = result.model_used or settings.GEMINI_MODEL
                return parsed, f"gemini:{resolved_model}"
            except Exception as exc:
                logger.warning("Gemini conversation payload error (%s)", exc.__class__.__name__)
        elif result.error_code != "missing_key":
            logger.warning("Gemini conversation fallback (%s)", result.error_code)

    local_turn = _build_local_conversation_turn(
        scenario=scenario,
        student_message=student_message,
        turn_index=turn_index,
        class_level=class_level,
    )
    return local_turn, "dinospeak-conversation-v1"
