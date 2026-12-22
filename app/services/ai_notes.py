from collections import Counter
import base64
from dataclasses import dataclass, field
import logging
from pathlib import Path
import re
from typing import Any, Callable

from pydantic import BaseModel, Field

from app.core.config import Settings
from app.schemas.study import (
    DiagramNode,
    DiagramSpec,
    ExamQAItem,
    FormulaItem,
    MindMapBranch,
    MindMapSpec,
    NoteSectionType,
    StickyColorTheme,
    StudyLanguage,
)

logger = logging.getLogger("dinospeak.ai_notes")

COLOR_CYCLE: tuple[StickyColorTheme, ...] = (
    "sunny_amber",
    "dino_green",
    "sky_blue",
    "lavender",
    "berry_coral",
)

STOPWORDS = {
    "a", "about", "above", "after", "again", "against", "all", "also", "am", "an",
    "and", "any", "are", "as", "at", "be", "because", "been", "before", "being",
    "below", "between", "both", "but", "by", "can", "could", "did", "do", "does",
    "doing", "down", "during", "each", "few", "for", "from", "further", "had",
    "has", "have", "having", "he", "her", "here", "hers", "herself", "him",
    "himself", "his", "how", "i", "if", "in", "into", "is", "it", "its", "itself",
    "just", "me", "more", "most", "my", "myself", "no", "nor", "not", "now", "of",
    "off", "on", "once", "only", "or", "other", "our", "ours", "ourselves", "out",
    "over", "own", "same", "she", "should", "so", "some", "such", "than", "that",
    "the", "their", "theirs", "them", "themselves", "then", "there", "these",
    "they", "this", "those", "through", "to", "too", "under", "until", "up",
    "very", "was", "we", "were", "what", "when", "where", "which", "while", "who",
    "whom", "why", "will", "with", "would", "you", "your", "yours", "yourself",
    "example", "examples", "chapter", "note", "notes", "page", "section", "using",
}

SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
WORD_RE = re.compile(r"[A-Za-z][A-Za-z\-]{2,}")
PAGE_MARKER_RE = re.compile(r"^\[Page\s+(\d+)\]$", re.IGNORECASE)
HEADING_LINE_RE = re.compile(
    r"^(?:\d+(?:\.\d+)*[\.\)]\s+|[A-Z\u0B80-\u0BFF][A-Za-z0-9\u0B80-\u0BFF\s,\-\(\)]{2,72}:?$)"
)
FORMULA_LINE_RE = re.compile(
    r"(?:[A-Za-z0-9\)\]]\s*=\s*[A-Za-z0-9\(\[]|[A-Za-z]+\s*→\s*[A-Za-z]+|\b[A-Z][a-z]?\d+(?:[A-Z][a-z]?\d*)*\b|[∑∫√∆±×÷≤≥≠≈²³])"
)

LOCAL_FALLBACK_PROVIDER = "local-extractive-fallback"


class GeminiQuotaPausedError(RuntimeError):
    """Raised when Gemini Free-Tier quota interrupts a multi-chunk generation job."""

    def __init__(
        self,
        message: str,
        *,
        completed_chunks: int,
        total_chunks: int,
        processed_pages: int,
        total_pages: int,
        chunk_cache: dict[str, Any],
    ) -> None:
        super().__init__(message)
        self.completed_chunks = completed_chunks
        self.total_chunks = total_chunks
        self.processed_pages = processed_pages
        self.total_pages = total_pages
        self.chunk_cache = chunk_cache


class _OfflineSumyTokenizer:
    """Zero-network English & Tamil tokenizer for Sumy LexRank summarization."""

    def to_sentences(self, text: str) -> list[str]:
        return [
            s.strip()
            for s in SENTENCE_SPLIT_RE.split(text.strip())
            if len(s.strip()) >= 8
        ]

    def to_words(self, sentence: str) -> list[str]:
        return re.findall(r"[A-Za-z0-9\u0B80-\u0BFF]+", sentence.lower())


def _lexrank_important_sentences(text: str, count: int = 3) -> list[str]:
    """Select central textbook sentences offline using Sumy LexRank."""
    sentences = [
        _simplify_sentence(s)
        for s in SENTENCE_SPLIT_RE.split(text.strip())
        if len(s.strip()) >= 12
    ]
    if len(sentences) <= count:
        return sentences

    try:
        from sumy.parsers.plaintext import PlaintextParser
        from sumy.summarizers.lex_rank import LexRankSummarizer

        parser = PlaintextParser.from_string(" ".join(sentences), _OfflineSumyTokenizer())
        summarizer = LexRankSummarizer()
        ranked = [
            _simplify_sentence(str(item))
            for item in summarizer(parser.document, count)
            if str(item).strip()
        ]
        if ranked:
            return ranked[:count]
    except Exception:
        pass
    return sentences[:count]


class StickyNoteDraft(BaseModel):
    """Structured handwritten notebook card generated from PDF study material."""

    title: str = Field(..., min_length=2, max_length=160)
    summary: str = Field(..., min_length=5)
    keywords: list[str] = Field(default_factory=list)
    definitions: list[str] = Field(default_factory=list)
    examples: list[str] = Field(default_factory=list)
    color_theme: StickyColorTheme = "sunny_amber"
    section_type: NoteSectionType = "sticky_note"
    language: StudyLanguage = "english"
    source_pages: list[int] = Field(default_factory=list)
    formulas: list[FormulaItem] = Field(default_factory=list)
    exam_qas: list[ExamQAItem] = Field(default_factory=list)
    mind_map: MindMapSpec | None = None
    diagram_spec: DiagramSpec | None = None


@dataclass
class SmartNotesPipelineOutput:
    drafts: list[StickyNoteDraft]
    engine: str
    generation_method_label: str
    processed_page_count: int
    total_page_count: int
    heading_inventory: list[dict[str, Any]]
    total_headings_count: int
    covered_headings_count: int
    heading_coverage_percent: int
    missing_topics: list[str]
    chunk_cache: dict[str, Any] = field(default_factory=dict)


def format_generation_method_label(engine: str) -> str:
    return "Local Extractive Engine (Free)"


def _simplify_sentence(sentence: str) -> str:
    cleaned = re.sub(r"\s+", " ", sentence).strip()
    cleaned = re.sub(r"\s*\([^)]{35,}\)", "", cleaned)
    replacements = (
        ("In order to ", "To "),
        ("in order to ", "to "),
        ("It is important to note that ", ""),
        ("it is important to note that ", ""),
        ("Therefore, ", "So, "),
        ("Consequently, ", "As a result, "),
        ("Additionally, ", "Also, "),
        ("Furthermore, ", "Also, "),
    )
    for src, dst in replacements:
        cleaned = cleaned.replace(src, dst)
    return cleaned.strip()


def _extract_keywords(text: str, limit: int = 5) -> list[str]:
    words = WORD_RE.findall(text)
    counts: Counter[str] = Counter()
    display_form: dict[str, str] = {}

    for word in words:
        lower = word.lower()
        if lower in STOPWORDS or len(lower) < 3:
            continue
        weight = 2 if word[0].isupper() else 1
        counts[lower] += weight
        if lower not in display_form or word[0].isupper():
            display_form[lower] = word

    return [display_form[key] for key, _ in counts.most_common(limit)]


def _parse_page_blocks(text: str, pages_metadata: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    if pages_metadata:
        cleaned = [p for p in pages_metadata if isinstance(p, dict)]
        if cleaned:
            return cleaned

    pages: list[dict[str, Any]] = []
    current_page = 1
    current_lines: list[str] = []
    for line in text.splitlines():
        m = PAGE_MARKER_RE.match(line.strip())
        if m:
            if current_lines:
                joined = "\n".join(current_lines).strip()
                pages.append({"page_number": current_page, "text": joined, "formulas": [], "headings": []})
                current_lines = []
            current_page = int(m.group(1))
        else:
            current_lines.append(line)
    if current_lines:
        pages.append(
            {
                "page_number": current_page,
                "text": "\n".join(current_lines).strip(),
                "formulas": [],
                "headings": [],
            }
        )
    return pages or [{"page_number": 1, "text": text, "formulas": [], "headings": []}]


def extract_heading_inventory_from_metadata(
    text: str,
    pages_metadata: list[dict[str, Any]] | None,
    existing_inventory: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Build or normalize ordered source headings & subheadings inventory across all pages."""
    if existing_inventory:
        cleaned = [
            {
                "id": str(item.get("id") or f"h{idx}"),
                "heading": str(item.get("heading", "")).strip(),
                "level": int(item.get("level", 2)),
                "page": int(item.get("page", 1)),
                "covered": bool(item.get("covered", False)),
            }
            for idx, item in enumerate(existing_inventory, start=1)
            if str(item.get("heading", "")).strip()
        ]
        if cleaned:
            return cleaned

    blocks = _parse_page_blocks(text, pages_metadata)
    inventory: list[dict[str, Any]] = []
    seen_norm: set[str] = set()

    for block in blocks:
        pno = int(block.get("page_number", 1))
        meta_headings = block.get("headings") or []
        if meta_headings:
            for item in meta_headings:
                raw_h = str(item.get("heading", "")).strip()
                norm = re.sub(r"[^a-z0-9\u0B80-\u0BFF]+", " ", raw_h.lower()).strip()
                if len(norm) >= 3 and norm not in seen_norm:
                    seen_norm.add(norm)
                    inventory.append(
                        {
                            "id": f"h{len(inventory) + 1}",
                            "heading": raw_h,
                            "level": int(item.get("level", 2)),
                            "page": int(item.get("page", pno)),
                            "covered": False,
                        }
                    )
        else:
            for raw_ln in str(block.get("text", "")).splitlines():
                ln = raw_ln.strip(" :•-")
                if (
                    3 <= len(ln) <= 72
                    and not ln.endswith(".")
                    and not ln.isdigit()
                    and HEADING_LINE_RE.match(ln)
                    and len(ln.split()) <= 9
                    and "=" not in ln
                ):
                    norm = re.sub(r"[^a-z0-9\u0B80-\u0BFF]+", " ", ln.lower()).strip()
                    if len(norm) >= 3 and norm not in seen_norm:
                        seen_norm.add(norm)
                        inventory.append(
                            {
                                "id": f"h{len(inventory) + 1}",
                                "heading": ln,
                                "level": 2,
                                "page": pno,
                                "covered": False,
                            }
                        )
    return inventory


_CTRL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_VALID_THEMES = {"sunny_amber", "dino_green", "sky_blue", "lavender", "berry_coral"}
_VALID_SECTIONS = {
    "summary",
    "revision",
    "definition",
    "formula",
    "concept",
    "exam_qa",
    "mind_map",
    "diagram",
    "sticky_note",
}
_THEME_ALIASES = {
    "yellow": "sunny_amber",
    "amber": "sunny_amber",
    "green": "dino_green",
    "mint": "dino_green",
    "blue": "sky_blue",
    "sky": "sky_blue",
    "purple": "lavender",
    "pink": "berry_coral",
    "coral": "berry_coral",
    "red": "berry_coral",
}


def _strip_ctrl(val: Any) -> str:
    s = _CTRL_CHARS_RE.sub("", str(val or ""))
    # Convert literal double-escaped \n and common LaTeX tokens into clean Unicode symbols
    s = s.replace("\\n", "\n")
    s = re.sub(r"\\frac\{([^}]+)\}\{([^}]+)\}", r"(\1)/(\2)", s)
    s = re.sub(r"\\sqrt\{([^}]+)\}", r"√(\1)", s)
    s = (
        s.replace("\\implies", "⇒")
        .replace("\\Rightarrow", "⇒")
        .replace("\\rightarrow", "→")
        .replace("\\times", "×")
        .replace("\\cdot", "·")
        .replace("\\propto", "∝")
        .replace("\\Delta", "Δ")
        .replace("\\approx", "≈")
    )
    s = re.sub(r"\\(?:text|mathrm|vec)\{([^}]+)\}", r"\1", s)
    s = s.replace("^-1", "⁻¹").replace("^-2", "⁻²").replace("^2", "²").replace("^3", "³")
    return re.sub(r"[ \t]+", " ", s).strip()


def _coerce_source_pages_list(raw: Any, fallback_pages: list[int] | None = None) -> list[int]:
    pages: list[int] = []
    if isinstance(raw, list):
        for item in raw:
            pages.extend(_coerce_source_pages_list(item))
    elif isinstance(raw, int) and not isinstance(raw, bool):
        if raw >= 1:
            pages.append(raw)
    elif isinstance(raw, str):
        for num in re.findall(r"\d+", raw):
            iv = int(num)
            if 1 <= iv <= 2000:
                pages.append(iv)
    dedup = sorted(set(pages))
    return dedup if dedup else (fallback_pages or [1])


def _sanitize_gemini_note_dict(
    raw: Any,
    *,
    language: StudyLanguage,
    default_pages: list[int] | None = None,
    idx_hint: int = 0,
) -> dict[str, Any] | None:
    """Normalize LLM JSON variations cleanly before Pydantic validation so chunks never crash."""
    if not isinstance(raw, dict):
        return None

    title = _strip_ctrl(raw.get("title") or raw.get("heading") or f"Study Concept {idx_hint + 1}")
    if len(title) < 2:
        title = f"Study Concept {idx_hint + 1}"
    title = title[:155]

    raw_summary = raw.get("summary") or raw.get("content") or raw.get("points") or ""
    if isinstance(raw_summary, list):
        summary = "\n".join(
            f"• {_strip_ctrl(x)}" for x in raw_summary if _strip_ctrl(x)
        )
    else:
        summary = _strip_ctrl(raw_summary)

    keywords = [_strip_ctrl(k) for k in (raw.get("keywords") or []) if _strip_ctrl(k)][:16]
    definitions = [_strip_ctrl(d) for d in (raw.get("definitions") or []) if _strip_ctrl(d)][:12]
    examples = [_strip_ctrl(e) for e in (raw.get("examples") or []) if _strip_ctrl(e)][:12]

    if len(summary) < 5:
        summary = " ".join(definitions or examples or keywords or [title])
    if len(summary) < 5:
        summary = f"Key concept notes for {title}."

    raw_sec = str(raw.get("section_type") or "sticky_note").strip().lower().replace("-", "_").replace(" ", "_")
    if raw_sec not in _VALID_SECTIONS:
        if "summary" in raw_sec or "overview" in raw_sec:
            raw_sec = "summary"
        elif "formula" in raw_sec or "equation" in raw_sec:
            raw_sec = "formula"
        elif "def" in raw_sec:
            raw_sec = "definition"
        elif "exam" in raw_sec or "qa" in raw_sec or "question" in raw_sec:
            raw_sec = "exam_qa"
        elif "mind" in raw_sec:
            raw_sec = "mind_map"
        elif "diagram" in raw_sec or "flow" in raw_sec:
            raw_sec = "diagram"
        elif "revis" in raw_sec:
            raw_sec = "revision"
        else:
            raw_sec = "concept"

    raw_theme = str(raw.get("color_theme") or "").strip().lower()
    if raw_theme not in _VALID_THEMES:
        raw_theme = _THEME_ALIASES.get(raw_theme, COLOR_CYCLE[idx_hint % len(COLOR_CYCLE)])

    src_pages = _coerce_source_pages_list(raw.get("source_pages"), default_pages)

    clean_formulas: list[dict[str, Any]] = []
    for f in (raw.get("formulas") or [])[:15]:
        if not isinstance(f, dict):
            continue
        expr = _strip_ctrl(f.get("expression") or f.get("formula") or "")
        if not expr:
            continue
        clean_formulas.append(
            {
                "name": _strip_ctrl(f.get("name") or "Formula")[:120],
                "expression": expr[:240],
                "meaning": _strip_ctrl(f.get("meaning") or "")[:340],
                "page_ref": f.get("page_ref"),
            }
        )

    _TEXTBOOK_QTYPES = {
        "mcq",
        "fill",
        "tf",
        "match",
        "assertion_reason",
        "short",
        "numerical",
        "detail",
        "hot",
        "solved",
        "textbook_exercise",
    }
    clean_qas: list[dict[str, Any]] = []
    for q in (raw.get("exam_qas") or [])[:45]:
        if not isinstance(q, dict):
            continue
        q_txt = _strip_ctrl(q.get("question") or "")
        a_txt = _strip_ctrl(q.get("answer") or "")
        if not q_txt or not a_txt:
            continue
        q_type = _strip_ctrl(q.get("question_type") or "practice").lower().replace(" ", "_") or "practice"
        raw_opts = q.get("options") or []
        opts = [_strip_ctrl(o)[:180] for o in raw_opts if _strip_ctrl(o)][:6] if isinstance(raw_opts, list) else []
        raw_src = _strip_ctrl(q.get("source_label") or "")
        if "solved" in raw_src.lower() or q_type == "solved":
            src_label = "Textbook Solved"
        elif "textbook" in raw_src.lower() or "exercise" in raw_src.lower() or q_type in _TEXTBOOK_QTYPES:
            src_label = "Textbook Exercise"
        else:
            src_label = "AI Practice"
        try:
            q_marks = max(1, min(10, int(q.get("marks", 2))))
        except Exception:
            q_marks = 2
        clean_qas.append(
            {
                "question": q_txt[:600],
                "answer": a_txt[:1800],
                "marks": q_marks,
                "page_ref": q.get("page_ref"),
                "question_type": q_type[:32],
                "options": opts,
                "source_label": src_label,
            }
        )

    clean_mm = None
    raw_mm = raw.get("mind_map")
    if isinstance(raw_mm, dict) and _strip_ctrl(raw_mm.get("center")):
        branches = []
        for br in raw_mm.get("branches") or []:
            if isinstance(br, dict) and _strip_ctrl(br.get("topic")):
                subs = [_strip_ctrl(s) for s in (br.get("subpoints") or []) if _strip_ctrl(s)]
                branches.append({"topic": _strip_ctrl(br.get("topic"))[:80], "subpoints": subs[:5]})
        if branches:
            clean_mm = {"center": _strip_ctrl(raw_mm.get("center"))[:80], "branches": branches[:6]}

    clean_diag = None
    raw_diag = raw.get("diagram_spec")
    if isinstance(raw_diag, dict) and _strip_ctrl(raw_diag.get("title")):
        nodes = []
        for n_idx, node in enumerate(raw_diag.get("nodes") or [], start=1):
            if isinstance(node, dict) and _strip_ctrl(node.get("label")):
                nodes.append(
                    {
                        "id": _strip_ctrl(node.get("id") or f"n{n_idx}"),
                        "label": _strip_ctrl(node.get("label"))[:60],
                        "sublabel": _strip_ctrl(node.get("sublabel") or "")[:60],
                    }
                )
        if nodes:
            arrows = [
                [str(a[0]), str(a[1])]
                for a in (raw_diag.get("arrows") or [])
                if isinstance(a, (list, tuple)) and len(a) >= 2
            ]
            clean_diag = {
                "title": _strip_ctrl(raw_diag.get("title"))[:90],
                "caption": _strip_ctrl(raw_diag.get("caption") or "")[:160],
                "diagram_type": _strip_ctrl(raw_diag.get("diagram_type") or "flowchart")[:32],
                "nodes": nodes[:6],
                "arrows": arrows[:6],
            }

    return {
        "title": title,
        "summary": summary,
        "keywords": keywords,
        "definitions": definitions,
        "examples": examples,
        "color_theme": raw_theme,
        "section_type": raw_sec,
        "language": language,
        "source_pages": src_pages,
        "formulas": clean_formulas,
        "exam_qas": clean_qas,
        "mind_map": clean_mm,
        "diagram_spec": clean_diag,
    }


def _split_into_sections(
    text: str, pages_metadata: list[dict[str, Any]] | None = None
) -> list[tuple[str, str, list[int]]]:
    """Split ALL extracted PDF pages into cohesive page-tracked topic sections using real headings."""
    page_blocks = _parse_page_blocks(text, pages_metadata)

    # Detect repeating running headers across pages (appear near top of >= 3 pages)
    top_counts: dict[str, int] = {}
    for b in page_blocks:
        lines = [ln.strip() for ln in str(b.get("text", "") or "").splitlines()[:4] if ln.strip()]
        seen_p: set[str] = set()
        for ln in lines:
            norm = re.sub(r"[^a-z0-9\u0B80-\u0BFF]+", " ", ln.lower()).strip()
            if norm and not norm.isdigit() and norm not in seen_p:
                seen_p.add(norm)
                top_counts[norm] = top_counts.get(norm, 0) + 1
    repeated_headers = {k for k, cnt in top_counts.items() if cnt >= 3}

    sections: list[tuple[str, list[str], set[int]]] = []
    current_title = "Key Concept"
    current_body: list[str] = []
    current_pages: set[int] = set()

    for block in page_blocks:
        pno = int(block.get("page_number", 1))
        p_text = _CTRL_CHARS_RE.sub("", str(block.get("text", "") or ""))
        if not p_text or "[Scanned page rendered to PNG" in p_text or "[Unreadable page" in p_text:
            continue

        known_page_headings = {
            re.sub(r"[^a-z0-9\u0B80-\u0BFF]+", " ", str(h.get("heading", "")).lower()).strip(): str(
                h.get("heading", "")
            ).strip()
            for h in (block.get("headings") or [])
            if isinstance(h, dict) and str(h.get("heading", "")).strip()
        }

        for raw_ln in p_text.splitlines():
            line = raw_ln.strip()
            if not line or line.isdigit():
                continue
            line_norm = re.sub(r"[^a-z0-9\u0B80-\u0BFF]+", " ", line.lower()).strip()
            if line_norm in repeated_headers:
                continue

            matched_heading: str | None = known_page_headings.get(line_norm)
            if not matched_heading and not known_page_headings:
                if (
                    4 <= len(line) <= 72
                    and not line.endswith((".", ",", ";"))
                    and re.match(r"^(?:chapter|unit|lesson|\d+\.\d+)", line, re.IGNORECASE)
                    and len(line.split()) <= 10
                    and "=" not in line
                ):
                    matched_heading = line.rstrip(":")

            if matched_heading and current_body:
                sections.append((current_title, current_body, current_pages or {pno}))
                current_title = matched_heading[:120]
                current_body = []
                current_pages = {pno}
            elif matched_heading and not current_body:
                current_title = matched_heading[:120]
                current_pages.add(pno)
            else:
                current_body.append(line)
                current_pages.add(pno)

    if current_body:
        sections.append((current_title, current_body, current_pages or {1}))

    if not sections:
        clean_plain = PAGE_MARKER_RE.sub("", _CTRL_CHARS_RE.sub("", text)).strip()
        return [("Study Overview", [clean_plain], [1])] if clean_plain else []

    normalized: list[tuple[str, str, list[int]]] = []
    for title, body_lines, page_set in sections:
        joined = " ".join(body_lines).strip()
        sentences = [s.strip() for s in SENTENCE_SPLIT_RE.split(joined) if s.strip()]
        sorted_pages = sorted(page_set)
        if len(sentences) <= 9:
            normalized.append((title, joined, sorted_pages))
        else:
            chunk_size = 8
            for idx in range(0, len(sentences), chunk_size):
                chunk = " ".join(sentences[idx : idx + chunk_size])
                part_no = (idx // chunk_size) + 1
                part_title = title if part_no == 1 else f"{title} (Part {part_no})"
                normalized.append((part_title, chunk, sorted_pages))

    return normalized[:80]


def _language_prefix(language: StudyLanguage, en: str, ta: str) -> str:
    if language == "tamil":
        return f"{ta} ({en})"
    if language == "bilingual":
        return f"{en} • {ta}"
    return en


def verify_heading_coverage(
    heading_inventory: list[dict[str, Any]],
    notes_or_drafts: list[Any],
) -> tuple[list[dict[str, Any]], int, int, int, list[str]]:
    """
    Compare identified source headings/subheadings against generated notes content.
    Returns (updated_inventory, covered_count, total_count, coverage_percent, missing_topics).
    """
    if not heading_inventory:
        # When source had zero detected headings (e.g. short unheaded paragraph), coverage reflects non-empty notes
        return [], 0, 0, (100 if notes_or_drafts else 0), []

    corpus_parts: list[str] = []
    for item in notes_or_drafts:
        title = getattr(item, "title", None) or (item.get("title") if isinstance(item, dict) else "")
        summary = getattr(item, "summary", None) or (item.get("summary") if isinstance(item, dict) else "")
        keywords = getattr(item, "keywords", None) or (item.get("keywords") if isinstance(item, dict) else [])
        defs = getattr(item, "definitions", None) or (item.get("definitions") if isinstance(item, dict) else [])
        exs = getattr(item, "examples", None) or (item.get("examples") if isinstance(item, dict) else [])
        corpus_parts.extend([str(title), str(summary)])
        corpus_parts.extend(str(k) for k in (keywords or []))
        corpus_parts.extend(str(d) for d in (defs or []))
        corpus_parts.extend(str(e) for e in (exs or []))
        mm = getattr(item, "mind_map", None) or (item.get("mind_map") if isinstance(item, dict) else None)
        if mm:
            branches = getattr(mm, "branches", None) or (mm.get("branches") if isinstance(mm, dict) else [])
            for br in branches or []:
                b_topic = getattr(br, "topic", None) or (br.get("topic") if isinstance(br, dict) else "")
                corpus_parts.append(str(b_topic))

    normalized_corpus = re.sub(r"[^a-z0-9\u0B80-\u0BFF]+", " ", " ".join(corpus_parts).lower())
    corpus_tokens = set(normalized_corpus.split())

    updated: list[dict[str, Any]] = []
    covered_count = 0
    missing: list[str] = []

    for entry in heading_inventory:
        h_text = str(entry.get("heading", "")).strip()
        h_norm = re.sub(r"[^a-z0-9\u0B80-\u0BFF]+", " ", h_text.lower()).strip()
        # Strip leading section numbering like "1.2 " for semantic comparison
        h_core = re.sub(r"^(?:\d+\s+)+", "", h_norm).strip() or h_norm
        h_tokens = [tok for tok in h_core.split() if len(tok) >= 3 and tok not in STOPWORDS]

        is_covered = False
        if h_core and h_core in normalized_corpus:
            is_covered = True
        elif h_tokens:
            overlap = sum(1 for tok in h_tokens if tok in corpus_tokens)
            if (overlap / len(h_tokens)) >= 0.6:
                is_covered = True

        if is_covered:
            covered_count += 1
        else:
            missing.append(h_text)

        updated.append({**entry, "covered": is_covered})

    total_count = len(updated)
    coverage_pct = round((covered_count / total_count) * 100) if total_count > 0 else 100
    return updated, covered_count, total_count, coverage_pct, missing


def _build_local_sticky_notes(
    *,
    text: str,
    chapter_title: str,
    class_level: int,
    language: StudyLanguage = "english",
    pages_metadata: list[dict[str, Any]] | None = None,
    is_scanned_pdf: bool = False,
    rendered_page_count: int = 0,
) -> list[StickyNoteDraft]:
    """
    Honest, grounded local extractive generator using PyMuPDF + sumy (zero external APIs).
    Never invents facts outside the PDF text; labels scanned PDFs transparently.
    """
    page_blocks = _parse_page_blocks(text, pages_metadata)
    real_text_blocks = [
        b
        for b in page_blocks
        if b.get("text")
        and "[Scanned page rendered to PNG" not in str(b.get("text"))
        and "[Unreadable page" not in str(b.get("text"))
    ]

    if not real_text_blocks and is_scanned_pdf:
        return [
            StickyNoteDraft(
                title=_language_prefix(
                    language,
                    f"{chapter_title}: Scanned Textbook Pages Ready",
                    "ஸ்கேன் செய்யப்பட்ட பாடப்புத்தக பக்கங்கள் தயார்",
                ),
                summary=(
                    f"Rendered {rendered_page_count or len(page_blocks)} scanned PDF page image(s) "
                    "using PyMuPDF. No selectable embedded text was present in this PDF. "
                    "Use Direct PDF Upload to publish image-based or scanned PDFs cleanly."
                ),
                keywords=["Scanned PDF", "PyMuPDF PNG", "Rendered Pages Ready"],
                definitions=[],
                examples=[],
                color_theme="sunny_amber",
                section_type="summary",
                language=language,
                source_pages=[int(b.get("page_number", 1)) for b in page_blocks[:10]],
            )
        ]

    sections = _split_into_sections(text, pages_metadata)
    notes: list[StickyNoteDraft] = []

    all_definitions: list[str] = []
    all_examples: list[str] = []
    all_formulas: list[FormulaItem] = []
    all_exam_qas: list[ExamQAItem] = []
    all_pages_used: set[int] = set()

    seen_expr: set[str] = set()
    for block in real_text_blocks:
        pno = int(block.get("page_number", 1))
        for raw_f in block.get("formulas") or []:
            expr = str(raw_f).strip()
            if expr and expr not in seen_expr:
                seen_expr.add(expr)
                all_formulas.append(
                    FormulaItem(
                        name=f"Formula / Equation (p.{pno})",
                        expression=expr,
                        meaning="Extracted directly from uploaded PDF",
                        page_ref=pno,
                    )
                )
        for line in str(block.get("text", "")).splitlines():
            ln = line.strip()
            if 5 <= len(ln) <= 130 and FORMULA_LINE_RE.search(ln) and ln not in seen_expr:
                seen_expr.add(ln)
                all_formulas.append(
                    FormulaItem(
                        name=f"Formula / Relation (p.{pno})",
                        expression=ln,
                        meaning="Extracted directly from uploaded PDF",
                        page_ref=pno,
                    )
                )

    for index, (raw_title, section_text, src_pages) in enumerate(sections):
        all_pages_used.update(src_pages)
        sentences = [
            _simplify_sentence(s)
            for s in SENTENCE_SPLIT_RE.split(section_text)
            if len(s.strip()) >= 8
        ]
        if not sentences:
            sentences = [_simplify_sentence(section_text)]

        definitions: list[str] = []
        examples: list[str] = []
        core_sentences: list[str] = []

        for sentence in sentences:
            lower = sentence.lower()
            if any(
                marker in lower
                for marker in ("for example", "e.g.", "such as", "for instance", "example:")
            ):
                examples.append(sentence)
                all_examples.append(sentence)
            elif any(
                marker in lower
                for marker in (
                    " is defined as ",
                    " refers to ",
                    " means ",
                    " is the process ",
                    " is a ",
                    " are ",
                )
            ) and len(definitions) < 3:
                definitions.append(sentence)
                all_definitions.append(sentence)
                core_sentences.append(sentence)
            else:
                core_sentences.append(sentence)

        max_summary_sentences = 2 if class_level <= 5 else 3
        ranked_input = " ".join(core_sentences or sentences)
        summary_parts = _lexrank_important_sentences(ranked_input, count=max_summary_sentences)
        if not summary_parts:
            summary_parts = (core_sentences or sentences)[:max_summary_sentences]
        summary = " ".join(summary_parts).strip()
        if len(summary) < 10:
            summary = f"{chapter_title}: {section_text[:280]}"

        title = raw_title[:155].strip() or f"{chapter_title} - Note {index + 1}"
        keywords = _extract_keywords(section_text, limit=5)

        if definitions and len(all_exam_qas) < 8:
            lead_kw = keywords[0] if keywords else title
            all_exam_qas.append(
                ExamQAItem(
                    question=f"Define / Explain {lead_kw} based on {chapter_title} (p.{src_pages[0]}).",
                    answer=definitions[0],
                    marks=2,
                    page_ref=src_pages[0],
                )
            )
        elif summary_parts and len(all_exam_qas) < 8:
            all_exam_qas.append(
                ExamQAItem(
                    question=f"Write short revision points on {title} (p.{src_pages[0]}).",
                    answer=summary,
                    marks=3,
                    page_ref=src_pages[0],
                )
            )

        notes.append(
            StickyNoteDraft(
                title=title,
                summary=summary,
                keywords=keywords,
                definitions=definitions[:3],
                examples=examples[:3],
                color_theme=COLOR_CYCLE[index % len(COLOR_CYCLE)],
                section_type="concept" if index == 0 else "sticky_note",
                language=language,
                source_pages=src_pages,
            )
        )

    all_text_joined = " ".join(str(b.get("text", "")) for b in real_text_blocks)
    global_keywords = _extract_keywords(all_text_joined, limit=6)
    sorted_all_pages = sorted(all_pages_used) or [1]

    summary_sentences = _lexrank_important_sentences(all_text_joined, count=4)
    chapter_summary_text = " ".join(summary_sentences).strip() or f"Revision overview for {chapter_title}."
    notes.insert(
        0,
        StickyNoteDraft(
            title=_language_prefix(
                language,
                f"Chapter Summary & Quick Revision: {chapter_title}",
                "அத்தியாயச் சுருக்கம் & விரைவு மீள்பார்வை",
            )[:155],
            summary=chapter_summary_text,
            keywords=global_keywords[:5],
            definitions=all_definitions[:2],
            examples=all_examples[:2],
            color_theme="sunny_amber",
            section_type="summary",
            language=language,
            source_pages=sorted_all_pages,
        ),
    )

    if all_formulas:
        notes.append(
            StickyNoteDraft(
                title=_language_prefix(
                    language,
                    f"Key Formulas & Equations ({len(all_formulas[:10])})",
                    "முக்கிய சூத்திரங்கள்",
                )[:155],
                summary="Extracted equations and symbolic expressions directly from the uploaded PDF.",
                keywords=global_keywords[:4],
                color_theme="sky_blue",
                section_type="formula",
                language=language,
                source_pages=sorted({f.page_ref or 1 for f in all_formulas[:10]}),
                formulas=all_formulas[:10],
            )
        )

    if all_exam_qas:
        notes.append(
            StickyNoteDraft(
                title=_language_prefix(
                    language,
                    "Practice Revision Questions & Answers",
                    "பயிற்சி தேர்வு வினா-விடைகள்",
                )[:155],
                summary="Practice questions and answers grounded strictly in the uploaded textbook pages.",
                keywords=global_keywords[:4],
                color_theme="berry_coral",
                section_type="exam_qa",
                language=language,
                source_pages=sorted_all_pages,
                exam_qas=all_exam_qas[:8],
            )
        )

    branches = [
        MindMapBranch(
            topic=title[:50],
            subpoints=_extract_keywords(sec_text, limit=3) or ["Key topic"],
        )
        for title, sec_text, _ in sections[:6]
    ]
    diagram_nodes = [
        DiagramNode(
            id=f"n{i+1}",
            label=title[:32],
            sublabel=f"p.{pages[0]}" if pages else "",
        )
        for i, (title, _, pages) in enumerate(sections[:5])
    ]
    if len(diagram_nodes) == 1:
        diagram_nodes.append(
            DiagramNode(
                id="n2",
                label=(global_keywords[0] if global_keywords else "Key Takeaways"),
                sublabel="Revision",
            )
        )
    diagram_arrows = [
        [diagram_nodes[i].id, diagram_nodes[i + 1].id]
        for i in range(len(diagram_nodes) - 1)
    ]

    notes.append(
        StickyNoteDraft(
            title=_language_prefix(
                language,
                f"Visual Mind Map & Concept Flow: {chapter_title}",
                "மன வரைபடம் & கருத்து ஓட்டப்படம்",
            )[:155],
            summary="Visual memory map linking main chapter topics, key terms, and page references.",
            keywords=global_keywords[:5],
            color_theme="lavender",
            section_type="mind_map",
            language=language,
            source_pages=sorted_all_pages,
            mind_map=MindMapSpec(center=chapter_title[:60], branches=branches),
            diagram_spec=DiagramSpec(
                title=f"{chapter_title} Flow",
                caption="Extracted topic sequence from uploaded PDF",
                diagram_type="flowchart",
                nodes=diagram_nodes,
                arrows=diagram_arrows,
            ),
        )
    )

    return notes


def _grade_pedagogy_prompt(class_level: int) -> str:
    if class_level <= 3:
        return (
            "CLASS 1-3 STYLE: Use very simple everyday words, short playful sentences, "
            "easy relatable daily-life examples, and clear picture/story-like memory hints."
        )
    if class_level <= 5:
        return (
            "CLASS 4-5 STYLE: Use simple explanations, short crisp bullet points, "
            "clear definitions, and easy 1-mark / 2-mark revision questions."
        )
    if class_level <= 8:
        return (
            "CLASS 6-8 STYLE: Create structured short notes with clear definitions, "
            "key formulas, mind-map branches, flowcharts, and 1/2/3-mark revision Q&As."
        )
    if class_level <= 10:
        return (
            "CLASS 9-10 BOARD EXAM STYLE: Create crisp public-exam revision notes with "
            "important definitions, formulas, worked examples, common mistakes to avoid, "
            "quick revision points, and 1/2/3/5-mark practice Q&As."
        )
    return (
        "CLASS 11-12 PUBLIC EXAM STYLE: Provide rigorous, syllabus-complete short notes "
        "preserving all subject headings, definitions, exact scientific formulas, essential "
        "derivations/laws, step-by-step solved numerical/conceptual examples, diagrams/flowcharts, "
        "memory tricks, and 1-mark, 2-mark, 3-mark, and 5-mark practice Q&As."
    )


def _language_prompt_rule(language: StudyLanguage) -> str:
    if language == "tamil":
        return (
            "Write explanations in clear natural Tamil (தமிழ்) while keeping original "
            "scientific terminology/formulas accurate and preserving original heading sequence."
        )
    if language == "bilingual":
        return (
            "Write bilingual English + Tamil (தமிழ்) notes: give crisp English points "
            "paired with concise Tamil translations/explanations."
        )
    return "Write clear, concise, public-exam-ready English short notes."


_SEC_NUM_RE = re.compile(r"(?:^|\b)(\d+(?:\.\d+){1,3})\b")
_ROMAN_SEC_RE = re.compile(r"^(I|II|III|IV|V|VI|VII|VIII|IX|X)\.\s+")
_ROMAN_ORDER = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10}


def _sort_drafts_in_textbook_order(drafts: list[StickyNoteDraft]) -> list[StickyNoteDraft]:
    """Keep generated Smart Notes in exact textbook reading & section sequence."""

    def _sort_key(item: tuple[int, StickyNoteDraft]) -> tuple[int, int, tuple[int, ...], int]:
        orig_idx, d = item
        sec_t = (d.section_type or "").lower()
        title_s = (d.title or "").strip()
        min_p = min(d.source_pages) if d.source_pages else 1

        if sec_t == "summary" and orig_idx <= 2 and min_p <= 2:
            return (0, min_p, (0,), orig_idx)
        if sec_t == "mind_map":
            return (3, min_p, (999,), orig_idx)
        if sec_t == "exam_qa" and any(k in title_s.lower() for k in ("exercise", "question", "revision bank", "hot")):
            return (2, min_p, (900,), orig_idx)

        m_sec = _SEC_NUM_RE.search(title_s)
        if m_sec:
            parts = tuple(int(p) for p in m_sec.group(1).split("."))
            return (1, min_p, parts, orig_idx)
        m_rom = _ROMAN_SEC_RE.match(title_s)
        if m_rom:
            return (2, min_p, (100 + _ROMAN_ORDER.get(m_rom.group(1), 99),), orig_idx)
        return (1, min_p, (99, 0), orig_idx)

    return [d for _, d in sorted(enumerate(drafts), key=_sort_key)]


def _partition_pages_into_chunks(
    page_blocks: list[dict[str, Any]],
    *,
    max_chars_per_chunk: int = 8500,
    max_pages_per_chunk: int = 5,
) -> list[list[dict[str, Any]]]:
    """Group all PDF pages cleanly into ordered chunks without skipping any page."""
    chunks: list[list[dict[str, Any]]] = []
    current_chunk: list[dict[str, Any]] = []
    current_chars = 0

    for block in page_blocks:
        p_text = str(block.get("text", "") or "")
        block_len = max(250, len(p_text))
        if current_chunk and (
            len(current_chunk) >= max_pages_per_chunk
            or current_chars + block_len > max_chars_per_chunk
        ):
            chunks.append(current_chunk)
            current_chunk = []
            current_chars = 0
        current_chunk.append(block)
        current_chars += block_len

    if current_chunk:
        chunks.append(current_chunk)
    return chunks


def run_smart_notes_pipeline(
    *,
    extracted_text: str,
    subject_name: str,
    chapter_title: str,
    class_level: int,
    settings: Settings,
    education_board: str = "CBSE",
    language: StudyLanguage = "english",
    pages_metadata: list[dict[str, Any]] | None = None,
    existing_inventory: list[dict[str, Any]] | None = None,
    existing_chunk_cache: dict[str, Any] | None = None,
    is_scanned_pdf: bool = False,
    rendered_page_count: int = 0,
    scanned_dir: Path | None = None,
    allow_fallback: bool = True,
    on_stage: Callable[[str, str, int, int, dict[str, Any]], None] | None = None,
) -> SmartNotesPipelineOutput:
    """
    Execute the local multi-page Smart Notes pipeline (PyMuPDF + sumy, zero external APIs):
    1. Build heading/subheading inventory across all pages.
    2. Extract structured definitions, formulas, examples, and diagrams locally.
    3. Verify heading coverage cleanly.
    """
    page_blocks = _parse_page_blocks(extracted_text, pages_metadata)
    total_pages = max(1, len(page_blocks))

    def emit(stage: str, label: str, pct: int, proc_pages: int, cache: dict[str, Any]) -> None:
        if on_stage:
            on_stage(stage, label, pct, proc_pages, cache)

    cache: dict[str, Any] = dict(existing_chunk_cache or {})
    chunks_map: dict[str, list[dict[str, Any]]] = dict(cache.get("chunks") or {})

    emit("headings", "Stage 3/10: Identifying all textbook headings & subheadings...", 28, total_pages, cache)
    heading_inventory = extract_heading_inventory_from_metadata(
        extracted_text, page_blocks, existing_inventory
    )

    emit(
        "generating",
        "Stage 5/10: Generating grounded study points via Local Extractive Engine...",
        65,
        total_pages,
        cache,
    )
    drafts = _build_local_sticky_notes(
        text=extracted_text,
        chapter_title=chapter_title,
        class_level=class_level,
        language=language,
        pages_metadata=page_blocks,
        is_scanned_pdf=is_scanned_pdf,
        rendered_page_count=rendered_page_count,
    )
    engine_used = LOCAL_FALLBACK_PROVIDER

    # Ensure visual Mind Map & Diagram Spec exists
    emit("diagrams", "Stage 6/10: Preparing diagrams & mind maps...", 82, total_pages, cache)
    if drafts and not any(d.diagram_spec is not None for d in drafts):
        nodes = [
            DiagramNode(
                id=f"n{idx}",
                label=d.title[:30],
                sublabel=(d.section_type or "concept").replace("_", " ").title(),
            )
            for idx, d in enumerate(drafts[:5], start=1)
        ]
        if nodes:
            target = next((d for d in drafts if d.mind_map is not None), drafts[-1])
            target.diagram_spec = DiagramSpec(
                title=f"{chapter_title} Concept Flow",
                caption="Structured topic sequence from uploaded textbook",
                diagram_type="flowchart",
                nodes=nodes,
                arrows=[[nodes[i].id, nodes[i + 1].id] for i in range(len(nodes) - 1)],
            )

    emit("verifying", "Stage 8/10: Verifying source heading & syllabus coverage...", 88, total_pages, cache)
    updated_inv, covered_cnt, total_h, coverage_pct, missing_topics = verify_heading_coverage(
        heading_inventory, drafts
    )

    drafts = _sort_drafts_in_textbook_order(drafts)

    processed_pages = sum(1 for b in page_blocks if not b.get("unreadable"))
    return SmartNotesPipelineOutput(
        drafts=drafts,
        engine=engine_used,
        generation_method_label=format_generation_method_label(engine_used),
        processed_page_count=processed_pages,
        total_page_count=total_pages,
        heading_inventory=updated_inv,
        total_headings_count=total_h,
        covered_headings_count=covered_cnt,
        heading_coverage_percent=coverage_pct,
        missing_topics=missing_topics,
        chunk_cache=cache,
    )


def generate_sticky_notes(
    *,
    extracted_text: str,
    subject_name: str,
    chapter_title: str,
    class_level: int,
    settings: Settings,
    education_board: str = "CBSE",
    language: StudyLanguage = "english",
    pages_metadata: list[dict[str, Any]] | None = None,
    is_scanned_pdf: bool = False,
    rendered_page_count: int = 0,
    scanned_image_paths: list[Path] | None = None,
) -> tuple[list[StickyNoteDraft], str]:
    """Backward-compatible wrapper returning `(drafts, engine)`."""
    scanned_dir = scanned_image_paths[0].parent if scanned_image_paths else None
    out = run_smart_notes_pipeline(
        extracted_text=extracted_text,
        subject_name=subject_name,
        chapter_title=chapter_title,
        class_level=class_level,
        settings=settings,
        education_board=education_board,
        language=language,
        pages_metadata=pages_metadata,
        is_scanned_pdf=is_scanned_pdf,
        rendered_page_count=rendered_page_count,
        scanned_dir=scanned_dir,
        allow_fallback=True,
    )
    return out.drafts, out.engine
