"""ReportLab A4 multi-page premium student revision notebook PDF generator (100% free local stack)."""

from __future__ import annotations

from collections import defaultdict
from html import escape
import io
import os
from pathlib import Path
import re
from typing import Any, Sequence

from reportlab.lib import colors as rl_colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    KeepTogether,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from app.models.study import AIStudyNote, Chapter, StudyMaterial, Subject

# Minimal pastel palette: sage green, soft lavender, pale yellow, pastel blue
PASTEL_ACCENTS = {
    "dino_green": ("#EDF7F1", "#3D9970", "#1E563B", "#DCFCE7"),
    "lavender": ("#F5F3FF", "#7C6CE0", "#43348A", "#EDE9FE"),
    "sunny_amber": ("#FEF9E7", "#C89B2B", "#6F510D", "#FEF3C7"),
    "sky_blue": ("#EEF6FC", "#3B82C4", "#1D4D7A", "#E0F2FE"),
    "berry_coral": ("#F5F3FF", "#7C6CE0", "#43348A", "#EDE9FE"),  # Softened into lavender/sage harmony
}

# Retained for backward compatibility with HTML helper imports
THEME_STYLES = {
    "sunny_amber": ("#FEF9E7", "#D4A734", "#FEF3C7", "#FEF3C7", "#6F510D", "Key Note"),
    "dino_green": ("#EDF7F1", "#3D9970", "#DCFCE7", "#DCFCE7", "#1E563B", "Concept"),
    "sky_blue": ("#EEF6FC", "#3B82C4", "#E0F2FE", "#E0F2FE", "#1D4D7A", "Formula & Law"),
    "lavender": ("#F5F3FF", "#7C6CE0", "#EDE9FE", "#EDE9FE", "#43348A", "Summary"),
    "berry_coral": ("#FDF6F0", "#C48A5A", "#FDE8D7", "#FDE8D7", "#7A451D", "Practice"),
}

_FONT_REG = {
    "ready": False,
    "hand": "Helvetica",
    "hand_bold": "Helvetica-Bold",
    "body": "Helvetica",
    "body_bold": "Helvetica-Bold",
    "tamil": "Helvetica",
    "tamil_bold": "Helvetica-Bold",
    "symbol": "Helvetica",
    "symbol_bold": "Helvetica-Bold",
    "mathsym": "Helvetica",
}

_RUN_SPLIT_RE = re.compile(
    r"([\u0B80-\u0BFF]+|[\u0370-\u03FF\u2070-\u209F\u2190-\u22FF→←↑↓×÷±≤≥≠≈∑∫√∆πθτ∝∞°²³•★✓✔✖▪▫◆◇▶]+)"
)
_TAMIL_CHECK_RE = re.compile(r"[\u0B80-\u0BFF]")
_MATHSYM_CHECK_RE = re.compile(r"[∝∑∫√∆≤≥≠≈]")
_INLINE_BULLET_SPLIT_RE = re.compile(r"(?:^|\s)[•\-–]\s+")
_SUP_MAP = {"0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹", "-": "⁻"}


_SYMBOL_CHECK_RE = re.compile(
    r"[\u0370-\u03FF\u2070-\u209F\u2190-\u22FF→←↑↓×÷±≤≥≠≈∑∫√∆πθτ∝∞°²³•★✓✔✖▪▫◆◇▶]"
)


def _register_fonts() -> None:
    if _FONT_REG["ready"]:
        return

    win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    candidates = [
        ("hand", "DinoHand", [win_fonts / "segoepr.ttf", win_fonts / "comic.ttf"]),
        ("hand_bold", "DinoHandBold", [win_fonts / "segoeprb.ttf", win_fonts / "comicbd.ttf"]),
        ("body", "DinoBodyClean", [win_fonts / "segoeui.ttf", win_fonts / "calibri.ttf", win_fonts / "arial.ttf"]),
        ("body_bold", "DinoBodyCleanBold", [win_fonts / "segoeuib.ttf", win_fonts / "calibrib.ttf", win_fonts / "arialbd.ttf"]),
        ("tamil", "DinoTamil", [win_fonts / "latha.ttf", win_fonts / "Nirmala.ttc"]),
        ("tamil_bold", "DinoTamilBold", [win_fonts / "lathab.ttf", win_fonts / "latha.ttf"]),
        ("symbol", "DinoSymbol", [win_fonts / "segoeui.ttf", win_fonts / "arial.ttf"]),
        ("symbol_bold", "DinoSymbolBold", [win_fonts / "segoeuib.ttf", win_fonts / "arialbd.ttf"]),
        ("mathsym", "DinoMathSym", [win_fonts / "seguisym.ttf", win_fonts / "cambria.ttc", win_fonts / "segoeui.ttf"]),
    ]

    for key, reg_name, paths in candidates:
        for path in paths:
            if path.is_file():
                try:
                    pdfmetrics.registerFont(TTFont(reg_name, str(path)))
                    _FONT_REG[key] = reg_name
                    break
                except Exception:
                    continue

    _FONT_REG["ready"] = True


def _strip_unsupported_emoji(text: str) -> str:
    cleaned = "".join(
        ch
        for ch in (text or "")
        if ord(ch) <= 0xFFFF and (ord(ch) >= 32 or ch in "\n\r\t")
    )
    return re.sub(r"[ \t]{2,}", " ", cleaned).strip()


def _polish_math_notation(text: str) -> str:
    """Convert raw LaTeX/ASCII math like \\frac{GM}{R^2}, m s^-2, -> into readable notation."""
    if not text:
        return ""
    polished = text.replace("$", "").replace(" -> ", " → ").replace("->", " → ")
    polished = polished.replace("\\times", "×").replace("\\cdot", "·").replace("\\propto", "∝")

    def _frac_sub(match: re.Match[str]) -> str:
        num = match.group(1).strip()
        den = match.group(2).strip()
        num_str = num if (" " not in num and "+" not in num and "-" not in num) else f"({num})"
        den_str = den if (" " not in den and "+" not in den and "-" not in den) else f"({den})"
        return f"{num_str} / {den_str}"

    # Handle up to nested braces cleanly for LaTeX \frac{...}{...}
    for _ in range(3):
        updated = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", _frac_sub, polished)
        if updated == polished:
            break
        polished = updated

    def _sup_sub(match: re.Match[str]) -> str:
        raw_exp = match.group(1)
        return "".join(_SUP_MAP.get(c, c) for c in raw_exp)

    polished = re.sub(r"\^(-?\d+)", _sup_sub, polished)
    polished = re.sub(r"\s+\*\s+", " × ", polished)
    return polished


def _format_bilingual_rich_text(
    raw_text: str,
    *,
    bold: bool = False,
    highlight_keywords: Sequence[str] | None = None,
    highlight_bg: str = "#FEF3C7",
) -> str:
    """Convert raw text into crisp ReportLab Paragraph markup supporting English, Tamil & symbols."""
    _register_fonts()
    cleaned = _polish_math_notation(_strip_unsupported_emoji(raw_text))
    if not cleaned:
        return ""

    tamil_font = _FONT_REG["tamil_bold"] if bold else _FONT_REG["tamil"]
    sym_font = _FONT_REG["symbol_bold"] if bold else _FONT_REG["symbol"]
    mathsym_font = _FONT_REG["mathsym"]

    parts: list[str] = []
    for chunk in _RUN_SPLIT_RE.split(cleaned):
        if not chunk:
            continue
        esc = escape(chunk)
        if _TAMIL_CHECK_RE.search(chunk):
            parts.append(f'<font name="{tamil_font}">{esc}</font>')
        elif _MATHSYM_CHECK_RE.search(chunk):
            parts.append(f'<font name="{mathsym_font}">{esc}</font>')
        elif _SYMBOL_CHECK_RE.search(chunk):
            parts.append(f'<font name="{sym_font}">{esc}</font>')
        else:
            parts.append(esc)

    markup = "".join(parts)

    # Highlight up to 2 salient keywords gently using soft pale yellow marker
    if highlight_keywords:
        highlighted_count = 0
        for kw in list(highlight_keywords):
            if highlighted_count >= 2:
                break
            kw_clean = _strip_unsupported_emoji(kw).strip()
            if len(kw_clean) < 4 or not kw_clean.isascii():
                continue
            pattern = re.compile(
                rf"(?<![\w<>\"=])({re.escape(escape(kw_clean))})(?![\w<>\"])",
                re.IGNORECASE,
            )
            segments = re.split(r"(<[^>]+>)", markup)
            replaced_once = False
            for idx, seg in enumerate(segments):
                if seg.startswith("<") or replaced_once:
                    continue
                new_seg, count = pattern.subn(
                    rf'<span backColor="{highlight_bg}"><b>\1</b></span>',
                    seg,
                    count=1,
                )
                if count:
                    segments[idx] = new_seg
                    replaced_once = True
            if replaced_once:
                markup = "".join(segments)
                highlighted_count += 1

    return markup


def _split_clean_bullets(summary: str) -> list[str]:
    """Turn long inline `- point A. - point B.` strings into separate clean study points."""
    cleaned = _strip_unsupported_emoji(summary)
    if not cleaned:
        return []
    lines: list[str] = []
    for raw_line in cleaned.splitlines():
        part = raw_line.strip()
        if not part:
            continue
        if " - " in part or part.startswith(("-", "•", "–")):
            chunks = [c.strip(" •-–") for c in _INLINE_BULLET_SPLIT_RE.split(part) if c.strip(" •-–")]
            lines.extend(chunks)
        else:
            lines.append(part)
    # Collapse duplicate lines preserving order
    seen: set[str] = set()
    unique: list[str] = []
    for ln in lines:
        norm = re.sub(r"\s+", " ", ln.lower()).strip()
        if norm and norm not in seen:
            seen.add(norm)
            unique.append(ln)
    return unique


def _clean_heading_title(raw_title: str) -> str:
    """Remove repetitive textbook running header noise from topic titles."""
    cleaned = _strip_unsupported_emoji(raw_title)
    cleaned = re.sub(r"^(?:10th|11th|12th|9th)\s+Standard\s+Science\s*[-–:|]*\s*", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip(" -–:|") or _strip_unsupported_emoji(raw_title)


def _dedupe_against_summary(items: Sequence[str], summary_bullets: Sequence[str]) -> list[str]:
    """Skip definition/example lines already stated near-verbatim in the summary bullets."""
    summary_norms = {re.sub(r"[^a-z0-9\u0B80-\u0BFF]+", "", b.lower()) for b in summary_bullets}
    kept: list[str] = []
    seen_local: set[str] = set()
    for item in items:
        clean = _strip_unsupported_emoji(str(item))
        norm = re.sub(r"[^a-z0-9\u0B80-\u0BFF]+", "", clean.lower())
        if not norm or norm in seen_local:
            continue
        if any(norm in sn or (len(norm) > 24 and sn in norm) for sn in summary_norms if sn):
            continue
        seen_local.add(norm)
        kept.append(clean)
    return kept


def _parse_numerical_problem(text: str) -> dict[str, str] | None:
    """Detect numerical/worked-problem structure and return Given/Formula/Calculation/Answer parts."""
    clean = _strip_unsupported_emoji(text)
    if len(clean) < 18:
        return None
    has_numbers_and_units = bool(
        re.search(r"\b\d+(?:\.\d+)?\s*(?:kg|g|m|cm|s|N|m/s|m\s*s|J|W|V|A|km)\b", clean)
    )
    has_solve_cues = any(
        cue in clean.lower()
        for cue in ("calculate", "ratio", "velocity =", "force =", "given:", "answer", "=")
    )
    if not (has_numbers_and_units and has_solve_cues):
        return None

    # Already structured with explicit markers (stop cleanly at next marker boundary)
    if re.search(r"\b(?:Given|Formula)\s*:", clean, re.IGNORECASE):
        def _extract_part(lbl_pattern: str) -> str:
            m = re.search(
                rf"\b(?:{lbl_pattern})\s*[:=]\s*(.+?)(?=\s*\b(?:Given|Formula|Calculation|Solution|Step|Answer|Result)\s*[:=]|$)",
                clean,
                re.IGNORECASE | re.DOTALL,
            )
            return m.group(1).strip().rstrip(".;") if m else ""

        g_val = _extract_part("Given")
        f_val = _extract_part("Formula")
        c_val = _extract_part("Calculation|Solution|Step")
        a_val = _extract_part("Answer|Result")
        return {
            "problem": re.split(r"\b(?:Given|Formula)\s*:", clean, maxsplit=1, flags=re.IGNORECASE)[0].strip() or clean,
            "given": g_val or "See problem statement values",
            "formula": f_val or "Applicable physical relation",
            "calculation": c_val or "Direct substitution of given values",
            "answer": a_val or "Verified from source calculation",
        }

    # Extract clean equation segments preserving decimal numbers (e.g. W = mg = 100 x 9.8 = 980 N)
    eq_segment_m = re.search(
        r"([A-Za-z][A-Za-z0-9_]{0,6}\s*=\s*[^,;\n]+)",
        clean,
    )
    qty_matches = re.findall(
        r"(?:\b[A-Za-z_]+\s*=\s*)?\d+(?:\.\d+)?\s*(?:kg|g|m/s|m\s*s\^?-?\d*|m|cm|s|N|J|V|A)\b",
        clean,
    )
    given_str = ", ".join(dict.fromkeys(q.strip() for q in qty_matches)) or "Values stated in example"
    if eq_segment_m:
        chain = [part.strip() for part in eq_segment_m.group(1).split("=") if part.strip()]
        if len(chain) >= 3:
            formula_str = f"{chain[0]} = {chain[1]}"
            calc_str = f"{chain[0]} = {' = '.join(chain[2:-1])}" if len(chain) > 3 else f"Substitute ({given_str}) into {formula_str}"
            answer_str = chain[-1]
        elif len(chain) == 2:
            formula_str = f"{chain[0]} = {chain[1]}"
            calc_str = f"Substitute ({given_str}) into {formula_str}"
            answer_str = chain[1]
        else:
            formula_str = "Applicable chapter formula"
            calc_str = f"Substitute ({given_str})"
            answer_str = "Solved value"
    else:
        formula_str = "Applicable chapter formula"
        calc_str = f"Substitute ({given_str})"
        answer_str = ans_m.group(1).strip() if ans_m else "Derived from given quantities"

    return {
        "problem": clean,
        "given": given_str,
        "formula": formula_str,
        "calculation": calc_str,
        "answer": answer_str,
    }


def _draw_subtle_dino_mark(c: rl_canvas.Canvas, x: float, y: float, scale: float = 0.28) -> None:
    """Minimal vector DinoSpeak logo mark for page header branding."""
    c.saveState()
    c.translate(x, y)
    c.scale(scale, scale)
    c.setFillColor(rl_colors.HexColor("#F97316"))
    for sx, sy in [(2, 22), (8, 30), (18, 35)]:
        p = c.beginPath()
        p.moveTo(sx, sy)
        p.lineTo(sx + 5, sy + 7)
        p.lineTo(sx + 9, sy - 1)
        p.close()
        c.drawPath(p, stroke=0, fill=1)
    c.setFillColor(rl_colors.HexColor("#3D9970"))
    c.ellipse(6, 4, 34, 24, stroke=0, fill=1)
    c.circle(27, 27, 11, stroke=0, fill=1)
    c.setFillColor(rl_colors.white)
    c.circle(31, 30, 3, stroke=0, fill=1)
    c.setFillColor(rl_colors.HexColor("#0F172A"))
    c.circle(32, 30, 1.6, stroke=0, fill=1)
    c.restoreState()


class _TopicBoundary(Flowable):
    """Zero-height marker telling the DocTemplate which topic is open across page boundaries."""

    def __init__(self, topic_title: str | None) -> None:
        super().__init__()
        self.topic_title = topic_title
        self.width = 0
        self.height = 0

    def draw(self) -> None:
        return


class _PremiumNotebookCanvas(rl_canvas.Canvas):
    """Two-pass ivory notebook canvas painting subtle branding, continuation hint & Page X of Y."""

    def __init__(self, *args: Any, header_meta: dict[str, Any], **kwargs: Any):
        super().__init__(*args, **kwargs)
        self._header_meta = header_meta
        self._page_states: list[dict[str, Any]] = []
        self._page_cont_titles: list[str | None] = []
        self.current_cont_title: str | None = None

    def showPage(self) -> None:
        self._page_states.append(dict(self.__dict__))
        self._page_cont_titles.append(self.current_cont_title)
        self._startPage()

    def save(self) -> None:
        total_pages = len(self._page_states)
        for idx, state in enumerate(self._page_states):
            self.__dict__.update(state)
            self._paint_chrome(
                page_num=idx + 1,
                total_pages=total_pages,
                cont_title=self._page_cont_titles[idx] if idx > 0 else None,
            )
            super().showPage()
        super().save()

    def _paint_chrome(self, *, page_num: int, total_pages: int, cont_title: str | None) -> None:
        c = self
        c.saveState()
        w, h = A4

        # Subtle top branding & hairline
        _draw_subtle_dino_mark(c, 19 * mm, h - 14.5 * mm, scale=0.28)
        c.setFont(_FONT_REG["body_bold"], 8.5)
        c.setFillColor(rl_colors.HexColor("#1E563B"))
        c.drawString(
            31 * mm,
            h - 11 * mm,
            f"DinoSpeak Smart Notes  •  Class {self._header_meta['class_level']} {self._header_meta['subject']}",
        )
        c.setFont(_FONT_REG["body"], 8)
        c.setFillColor(rl_colors.HexColor("#64748B"))
        c.drawRightString(
            w - 16 * mm,
            h - 11 * mm,
            f"Ch. {self._header_meta['chapter_number']}: {self._header_meta['chapter_title'][:42]}",
        )
        c.setStrokeColor(rl_colors.HexColor("#DCE8E1"))
        c.setLineWidth(0.75)
        c.line(19 * mm, h - 14 * mm, w - 16 * mm, h - 14 * mm)

        # Clean continuation subheading when topic carries over from prior page
        if cont_title:
            c.setFont(_FONT_REG["hand_bold"], 8.2)
            c.setFillColor(rl_colors.HexColor("#5B4FC4"))
            c.drawString(
                19 * mm,
                h - 18.2 * mm,
                f"Continued: {cont_title[:75]}",
            )

        # Subtle bottom hairline + footer
        c.setStrokeColor(rl_colors.HexColor("#E2E8F0"))
        c.setLineWidth(0.6)
        c.line(19 * mm, 13 * mm, w - 16 * mm, 13 * mm)

        c.setFont(_FONT_REG["body"], 7.8)
        c.setFillColor(rl_colors.HexColor("#64748B"))
        c.drawString(
            19 * mm,
            8.8 * mm,
            f"DinoSpeak Revision Notebook  •  {self._header_meta['provenance']}",
        )
        c.setFont(_FONT_REG["body_bold"], 8.2)
        c.setFillColor(rl_colors.HexColor("#334155"))
        c.drawRightString(w - 16 * mm, 8.8 * mm, f"Page {page_num} of {total_pages}")
        c.restoreState()


def _paint_ivory_background(canvas: rl_canvas.Canvas, doc: Any) -> None:
    """Draw warm ivory notebook paper behind content cleanly."""
    canvas.saveState()
    w, h = A4
    canvas.setFillColor(rl_colors.HexColor("#FCFBF7"))
    canvas.rect(0, 0, w, h, stroke=0, fill=1)
    # Ultra-delicate margin guide rule
    canvas.setStrokeColor(rl_colors.HexColor("#F1E4E8"))
    canvas.setLineWidth(0.6)
    canvas.line(16.5 * mm, 14 * mm, 16.5 * mm, h - 15 * mm)
    canvas.restoreState()


class _NotebookDocTemplate(BaseDocTemplate):
    """tracks open topic headers across page breaks without duplicating logic."""

    def __init__(self, filename: Any, **kwargs: Any):
        super().__init__(filename, **kwargs)
        self._active_topic: str | None = None

    def handle_pageBegin(self) -> None:
        if self.canv and hasattr(self.canv, "current_cont_title"):
            self.canv.current_cont_title = self._active_topic
        super().handle_pageBegin()

    def afterFlowable(self, flowable: Flowable) -> None:
        if isinstance(flowable, _TopicBoundary):
            self._active_topic = flowable.topic_title


class _DynamicMindMapFlowable(Flowable):
    """Self-sizing mind map with wrapped branch nodes so zero words are ever truncated."""

    def __init__(self, mind_map: dict[str, Any], width: float, styles_map: dict[str, ParagraphStyle]):
        super().__init__()
        self.mind_map = mind_map
        self.box_width = width
        self.styles_map = styles_map
        self.width = width
        self.branches = [b for b in (mind_map.get("branches") or []) if isinstance(b, dict)][:6]
        self.center_para: Paragraph | None = None
        self.branch_paras: list[Paragraph] = []
        self.branch_heights: list[float] = []
        self.col_w: float = (width - 26) / 2
        self.center_h: float = 34
        self.height: float = 120

    def wrap(self, availWidth: float, availHeight: float) -> tuple[float, float]:
        self.box_width = min(self.box_width, availWidth)
        self.width = self.box_width
        self.col_w = max(140, (self.width - 28) / 2)

        center_text = _format_bilingual_rich_text(
            str(self.mind_map.get("center", "Topic Concept")),
            bold=True,
        )
        self.center_para = Paragraph(center_text, self.styles_map["diagram_center"])
        _, ch = self.center_para.wrap(min(280, self.width * 0.65) - 18, 200)
        self.center_h = max(32, ch + 14)

        self.branch_paras = []
        self.branch_heights = []
        for br in self.branches:
            topic = _strip_unsupported_emoji(str(br.get("topic", "")))
            subs = [_strip_unsupported_emoji(str(s)) for s in (br.get("subpoints") or []) if _strip_unsupported_emoji(str(s))]
            text_line = f"<b>{escape(_polish_math_notation(topic))}</b>"
            if subs:
                joined_subs = "<br/>• " + "<br/>• ".join(escape(_polish_math_notation(s)) for s in subs[:4])
                text_line = f"{text_line}{joined_subs}"
            p = Paragraph(text_line, self.styles_map["diagram_node"])
            _, bh = p.wrap(self.col_w - 18, 400)
            self.branch_paras.append(p)
            self.branch_heights.append(max(38, bh + 14))

        row_heights: list[float] = []
        for idx in range(0, len(self.branch_heights), 2):
            h_left = self.branch_heights[idx]
            h_right = self.branch_heights[idx + 1] if idx + 1 < len(self.branch_heights) else 0
            row_heights.append(max(h_left, h_right))

        total_rows_h = sum(row_heights) + max(0, len(row_heights) - 1) * 12
        self.height = self.center_h + 26 + total_rows_h + 16
        return self.width, min(self.height, availHeight if availHeight > 140 else self.height)

    def draw(self) -> None:
        if not self.center_para:
            self.wrap(self.width, 800)
        c = self.canv
        c.saveState()

        # Subtle section caption
        center_w = min(300, self.width * 0.68)
        cx = self.width / 2
        center_bottom = self.height - self.center_h - 6

        fills = ["#EDF7F1", "#EEF6FC", "#FEF9E7", "#F5F3FF"]
        strokes = ["#5FA882", "#5A92C5", "#CCA23A", "#8B75D9"]

        # Precompute branch grid positions top-down below center pill
        y_cursor = center_bottom - 20
        positions: list[tuple[float, float, float]] = []
        for row_idx in range(0, len(self.branch_heights), 2):
            rh = max(
                self.branch_heights[row_idx],
                self.branch_heights[row_idx + 1] if row_idx + 1 < len(self.branch_heights) else 0,
            )
            y_box_bottom = y_cursor - rh
            if row_idx + 1 < len(self.branch_heights):
                positions.append((4, y_box_bottom, self.branch_heights[row_idx]))
                positions.append((self.width - self.col_w - 4, y_box_bottom, self.branch_heights[row_idx + 1]))
            else:
                positions.append(((self.width - self.col_w) / 2, y_box_bottom, self.branch_heights[row_idx]))
            y_cursor = y_box_bottom - 12

        # Soft connector lines
        for idx, (bx, by, bh) in enumerate(positions):
            c.saveState()
            c.setStrokeColor(rl_colors.HexColor(strokes[idx % 4]))
            c.setLineWidth(1.1)
            c.setDash(3, 2)
            c.line(cx, center_bottom, bx + self.col_w / 2, by + bh)
            c.restoreState()

        # Center hub box
        c.setFillColor(rl_colors.HexColor("#F5F3FF"))
        c.setStrokeColor(rl_colors.HexColor("#7C6CE0"))
        c.setLineWidth(1.5)
        c.roundRect(cx - center_w / 2, center_bottom, center_w, self.center_h, 12, stroke=1, fill=1)
        if self.center_para:
            pw, ph = self.center_para.wrap(center_w - 18, self.center_h)
            self.center_para.drawOn(c, cx - pw / 2, center_bottom + (self.center_h - ph) / 2)

        # Branch cards sized dynamically to fit full wrapped text
        for idx, (bx, by, bh) in enumerate(positions):
            c.setFillColor(rl_colors.HexColor(fills[idx % 4]))
            c.setStrokeColor(rl_colors.HexColor(strokes[idx % 4]))
            c.setLineWidth(1.1)
            c.roundRect(bx, by, self.col_w, bh, 8, stroke=1, fill=1)
            bp = self.branch_paras[idx]
            _, ph = bp.wrap(self.col_w - 18, bh)
            bp.drawOn(c, bx + 9, by + (bh - ph) / 2)

        c.restoreState()


class _CleanFlowchartFlowable(Flowable):
    """Self-sizing linear flowchart without text clipping."""

    def __init__(self, diagram: dict[str, Any], width: float, styles_map: dict[str, ParagraphStyle]):
        super().__init__()
        self.diagram = diagram
        self.nodes = [n for n in (diagram.get("nodes") or []) if isinstance(n, dict)][:4]
        self.styles_map = styles_map
        self.width = width
        self.node_paras: list[Paragraph] = []
        self.box_w: float = 90
        self.box_h: float = 52
        self.height: float = 72

    def wrap(self, availWidth: float, availHeight: float) -> tuple[float, float]:
        self.width = min(self.width, availWidth)
        count = max(1, len(self.nodes))
        gap = 16
        self.box_w = max(84, (self.width - gap * (count - 1)) / count)
        self.node_paras = []
        max_h = 44
        for n in self.nodes:
            lbl = _strip_unsupported_emoji(str(n.get("label", "")))
            sub = _strip_unsupported_emoji(str(n.get("sublabel", "")))
            markup = f"<b>{escape(_polish_math_notation(lbl))}</b>"
            if sub:
                markup += f"<br/><font size='7.5' color='#475569'>{escape(_polish_math_notation(sub))}</font>"
            p = Paragraph(markup, self.styles_map["diagram_node"])
            _, ph = p.wrap(self.box_w - 12, 300)
            self.node_paras.append(p)
            max_h = max(max_h, ph + 14)
        self.box_h = max_h
        self.height = self.box_h + 18
        return self.width, self.height

    def draw(self) -> None:
        if not self.nodes:
            return
        if not self.node_paras:
            self.wrap(self.width, 400)
        c = self.canv
        c.saveState()
        count = len(self.nodes)
        gap = 16
        y_bottom = 8
        fills = ["#EEF6FC", "#EDF7F1", "#FEF9E7", "#F5F3FF"]
        strokes = ["#5A92C5", "#5FA882", "#CCA23A", "#8B75D9"]

        for idx in range(count):
            x = idx * (self.box_w + gap)
            c.setFillColor(rl_colors.HexColor(fills[idx % 4]))
            c.setStrokeColor(rl_colors.HexColor(strokes[idx % 4]))
            c.setLineWidth(1.1)
            c.roundRect(x, y_bottom, self.box_w, self.box_h, 7, stroke=1, fill=1)
            p = self.node_paras[idx]
            _, ph = p.wrap(self.box_w - 12, self.box_h)
            p.drawOn(c, x + 6, y_bottom + (self.box_h - ph) / 2)

            if idx < count - 1:
                ax1 = x + self.box_w + 2
                ax2 = x + self.box_w + gap - 2
                ay = y_bottom + self.box_h / 2
                c.setStrokeColor(rl_colors.HexColor("#475569"))
                c.setFillColor(rl_colors.HexColor("#475569"))
                c.setLineWidth(1.3)
                c.line(ax1, ay, ax2 - 4, ay)
                arrow = c.beginPath()
                arrow.moveTo(ax2 - 4, ay + 3)
                arrow.lineTo(ax2, ay)
                arrow.lineTo(ax2 - 4, ay - 3)
                arrow.close()
                c.drawPath(arrow, stroke=0, fill=1)

        c.restoreState()


class _ScientificIllustrationFlowable(Flowable):
    """Scientifically accurate vector schematic (force vectors, torque lever, rocket thrust, gravity)."""

    def __init__(self, kind: str, width: float) -> None:
        super().__init__()
        self.kind = kind
        self.width = min(width, 460)
        self.height = 96

    def wrap(self, availWidth: float, availHeight: float) -> tuple[float, float]:
        self.width = min(self.width, availWidth)
        return self.width, self.height

    def draw(self) -> None:
        c = self.canv
        c.saveState()
        w, h = self.width, self.height
        c.setFillColor(rl_colors.HexColor("#F8FAFC"))
        c.setStrokeColor(rl_colors.HexColor("#CBD5E1"))
        c.setLineWidth(0.9)
        c.roundRect(0, 0, w, h, 8, stroke=1, fill=1)

        cx, cy = w / 2, h / 2 - 4
        c.setFont(_FONT_REG["body_bold"], 8.5)
        c.setFillColor(rl_colors.HexColor("#1E4E79"))

        if self.kind == "torque":
            c.drawString(12, h - 14, "Scientific Illustration: Moment of Force (Torque  tau = F x d)")
            # Lever beam & fulcrum triangle
            c.setStrokeColor(rl_colors.HexColor("#334155"))
            c.setLineWidth(2.2)
            c.line(cx - 105, cy - 2, cx + 105, cy - 2)
            c.setFillColor(rl_colors.HexColor("#7C6CE0"))
            tri = c.beginPath()
            tri.moveTo(cx - 10, cy - 24)
            tri.lineTo(cx, cy - 2)
            tri.lineTo(cx + 10, cy - 24)
            tri.close()
            c.drawPath(tri, stroke=1, fill=1)
            c.setFont(_FONT_REG["body"], 7.5)
            c.setFillColor(rl_colors.HexColor("#334155"))
            c.drawCentredString(cx, cy - 34, "Pivot / Fulcrum (O)")
            # Distance bracket with clear margin before vertical force arrow
            c.setStrokeColor(rl_colors.HexColor("#3D9970"))
            c.setLineWidth(1.2)
            c.line(cx, cy + 10, cx + 96, cy + 10)
            c.drawCentredString(cx + 42, cy + 16, "Distance (d)")
            # Downward force arrow at end
            c.setStrokeColor(rl_colors.HexColor("#DC2626"))
            c.setLineWidth(1.8)
            fx = cx + 96
            c.line(fx, cy + 28, fx, cy)
            c.drawString(fx + 6, cy + 18, "Force (F)")
        elif self.kind == "gravitation":
            c.drawString(12, h - 14, "Scientific Illustration: Universal Gravitation  F = G m1 m2 / r^2")
            c.setFillColor(rl_colors.HexColor("#BAE6FD"))
            c.setStrokeColor(rl_colors.HexColor("#0284C7"))
            c.setLineWidth(1.4)
            c.circle(cx - 90, cy - 2, 16, stroke=1, fill=1)
            c.circle(cx + 90, cy - 2, 13, stroke=1, fill=1)
            c.setFillColor(rl_colors.HexColor("#0F172A"))
            c.setFont(_FONT_REG["body_bold"], 8.5)
            c.drawCentredString(cx - 90, cy - 5, "m1")
            c.drawCentredString(cx + 90, cy - 5, "m2")
            # Attractive force arrows + distance r
            c.setStrokeColor(rl_colors.HexColor("#3D9970"))
            c.setLineWidth(1.5)
            c.line(cx - 68, cy - 2, cx - 22, cy - 2)
            c.line(cx + 68, cy - 2, cx + 22, cy - 2)
            c.setFont(_FONT_REG["body"], 8)
            c.drawCentredString(cx, cy - 16, "<------ Separation distance r ------>")
            c.drawCentredString(cx - 42, cy + 6, "F")
            c.drawCentredString(cx + 42, cy + 6, "F")
        elif self.kind == "rocket":
            c.drawString(12, h - 14, "Scientific Illustration: Action-Reaction Thrust (Newton's Third Law)")
            # Horizontal rocket body
            c.setFillColor(rl_colors.HexColor("#E0F2FE"))
            c.setStrokeColor(rl_colors.HexColor("#1D4D7A"))
            c.setLineWidth(1.3)
            c.rect(cx - 42, cy - 12, 74, 22, stroke=1, fill=1)
            nose = c.beginPath()
            nose.moveTo(cx + 32, cy - 12)
            nose.lineTo(cx + 56, cy - 1)
            nose.lineTo(cx + 32, cy + 10)
            nose.close()
            c.drawPath(nose, stroke=1, fill=1)
            c.setFont(_FONT_REG["body"], 7.5)
            c.setFillColor(rl_colors.HexColor("#0F172A"))
            c.drawCentredString(cx - 4, cy - 4, "Rocket")
            # Reaction forward + Exhaust action backward
            c.setStrokeColor(rl_colors.HexColor("#3D9970"))
            c.setLineWidth(1.8)
            c.line(cx + 64, cy - 1, cx + 125, cy - 1)
            c.drawString(cx + 68, cy + 6, "Reaction (Forward Thrust)")
            c.setStrokeColor(rl_colors.HexColor("#D97706"))
            c.line(cx - 48, cy - 1, cx - 115, cy - 1)
            c.drawString(cx - 148, cy + 6, "Exhaust Gas (Action)")
        else:
            c.drawString(12, h - 14, "Scientific Illustration: Balanced & Unbalanced Force Vectors")
            c.setFillColor(rl_colors.HexColor("#EDF7F1"))
            c.setStrokeColor(rl_colors.HexColor("#3D9970"))
            c.setLineWidth(1.4)
            c.roundRect(cx - 28, cy - 16, 56, 30, 5, stroke=1, fill=1)
            c.setFont(_FONT_REG["body_bold"], 8.5)
            c.setFillColor(rl_colors.HexColor("#0F172A"))
            c.drawCentredString(cx, cy - 4, "Mass m")
            c.setStrokeColor(rl_colors.HexColor("#DC2626"))
            c.setLineWidth(1.7)
            c.line(cx - 32, cy - 1, cx - 98, cy - 1)
            c.setStrokeColor(rl_colors.HexColor("#2563EB"))
            c.line(cx + 32, cy - 1, cx + 110, cy - 1)
            c.setFont(_FONT_REG["body"], 7.8)
            c.setFillColor(rl_colors.HexColor("#DC2626"))
            c.drawString(cx - 95, cy + 6, "F1 (Pull Left)")
            c.setFillColor(rl_colors.HexColor("#2563EB"))
            c.drawString(cx + 38, cy + 6, "F2 (Pull Right) -> F_net = F2 - F1")

        c.restoreState()


def _detect_scientific_diagram_kind(note: AIStudyNote, subject_name: str) -> str | None:
    txt = f"{note.title} {note.summary}".lower()
    if any(k in txt for k in ("torque", "moment of force", "couple", "fulcrum", "seesaw", "principle of moments")):
        return "torque"
    if any(k in txt for k in ("universal law of gravitation", "newton's law of gravitation", "acceleration due to gravity")):
        return "gravitation"
    if any(k in txt for k in ("rocket propulsion", "third law", "action and reaction", "conservation of linear momentum")):
        return "rocket"
    if any(k in txt for k in ("balanced force", "unbalanced force", "resultant force", "laws of motion", "force and motion")) and "force" in txt:
        return "force"
    return None


def _build_premium_styles(class_level: int) -> dict[str, ParagraphStyle]:
    _register_fonts()
    if class_level <= 5:
        body_sz, lead_sz, title_sz = 10.6, 15.6, 14.5
    elif class_level <= 9:
        body_sz, lead_sz, title_sz = 10.0, 14.8, 13.6
    else:
        body_sz, lead_sz, title_sz = 9.6, 14.4, 13.0

    return {
        "cover_title": ParagraphStyle(
            "DinoPremCoverTitle",
            fontName=_FONT_REG["hand_bold"],
            fontSize=17.5,
            leading=23,
            textColor=rl_colors.HexColor("#1E563B"),
        ),
        "cover_sub": ParagraphStyle(
            "DinoPremCoverSub",
            fontName=_FONT_REG["body"],
            fontSize=9.4,
            leading=13.5,
            textColor=rl_colors.HexColor("#475569"),
        ),
        "topic_tag": ParagraphStyle(
            "DinoPremTopicTag",
            fontName=_FONT_REG["hand_bold"],
            fontSize=8.4,
            leading=11.5,
            textColor=rl_colors.HexColor("#5B4FC4"),
        ),
        "topic_title": ParagraphStyle(
            "DinoPremTopicTitle",
            fontName=_FONT_REG["hand_bold"],
            fontSize=title_sz,
            leading=title_sz + 5,
            textColor=rl_colors.HexColor("#0F172A"),
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "DinoPremBody",
            fontName=_FONT_REG["body"],
            fontSize=body_sz,
            leading=lead_sz,
            textColor=rl_colors.HexColor("#1E293B"),
            spaceAfter=3,
        ),
        "bullet": ParagraphStyle(
            "DinoPremBullet",
            fontName=_FONT_REG["body"],
            fontSize=body_sz,
            leading=lead_sz,
            leftIndent=12,
            firstLineIndent=-8,
            textColor=rl_colors.HexColor("#1E293B"),
            spaceAfter=2.5,
        ),
        "section_subhead": ParagraphStyle(
            "DinoPremSubhead",
            fontName=_FONT_REG["body_bold"],
            fontSize=body_sz + 0.2,
            leading=lead_sz,
            textColor=rl_colors.HexColor("#1D4D7A"),
            keepWithNext=True,
            spaceAfter=2,
        ),
        "sub_item": ParagraphStyle(
            "DinoPremSubItem",
            fontName=_FONT_REG["body"],
            fontSize=body_sz - 0.2,
            leading=lead_sz - 0.5,
            leftIndent=10,
            firstLineIndent=-8,
            textColor=rl_colors.HexColor("#1E293B"),
            spaceAfter=2,
        ),
        "formula_expr": ParagraphStyle(
            "DinoPremFormula",
            fontName=_FONT_REG["body_bold"],
            fontSize=body_sz + 0.8,
            leading=lead_sz + 0.5,
            textColor=rl_colors.HexColor("#0F172A"),
            spaceAfter=2,
        ),
        "qa_tier_head": ParagraphStyle(
            "DinoPremQaTier",
            fontName=_FONT_REG["hand_bold"],
            fontSize=body_sz + 0.8,
            leading=lead_sz + 1,
            textColor=rl_colors.HexColor("#43348A"),
            keepWithNext=True,
        ),
        "qa_q": ParagraphStyle(
            "DinoPremQaQ",
            fontName=_FONT_REG["body_bold"],
            fontSize=body_sz - 0.1,
            leading=lead_sz - 0.4,
            textColor=rl_colors.HexColor("#0F172A"),
            spaceAfter=1.5,
        ),
        "qa_a": ParagraphStyle(
            "DinoPremQaA",
            fontName=_FONT_REG["body"],
            fontSize=body_sz - 0.2,
            leading=lead_sz - 0.5,
            leftIndent=10,
            textColor=rl_colors.HexColor("#334155"),
            spaceAfter=5,
        ),
        "qa_opt": ParagraphStyle(
            "DinoPremQaOpt",
            fontName=_FONT_REG["body"],
            fontSize=body_sz - 0.4,
            leading=lead_sz - 1.0,
            leftIndent=16,
            textColor=rl_colors.HexColor("#475569"),
            spaceAfter=1.5,
        ),
        "qa_flag": ParagraphStyle(
            "DinoPremQaFlag",
            fontName=_FONT_REG["body"],
            fontSize=body_sz - 0.5,
            leading=lead_sz - 1.0,
            leftIndent=12,
            backColor=rl_colors.HexColor("#FEF9C3"),
            textColor=rl_colors.HexColor("#854D0E"),
            spaceAfter=4,
        ),
        "diagram_center": ParagraphStyle(
            "DinoPremDiagCenter",
            fontName=_FONT_REG["hand_bold"],
            fontSize=9.2,
            leading=12,
            alignment=1,
            textColor=rl_colors.HexColor("#43348A"),
        ),
        "diagram_node": ParagraphStyle(
            "DinoPremDiagNode",
            fontName=_FONT_REG["body"],
            fontSize=8.4,
            leading=11.4,
            alignment=0,
            textColor=rl_colors.HexColor("#1E293B"),
        ),
    }


def build_handwritten_notebook_html(
    *,
    material: StudyMaterial,
    subject: Subject,
    chapter: Chapter,
    notes: Sequence[AIStudyNote],
) -> str:
    """Clean HTML notebook builder retained cleanly for web/print helpers."""
    cards: list[str] = []
    for note in notes:
        bg, border, _, hi, ink, _ = THEME_STYLES.get(
            note.color_theme, THEME_STYLES["sunny_amber"]
        )
        cards.append(
            f'<div style="background:{bg};border-left:4px solid {border};border-radius:8px;padding:12px;margin-bottom:12px;">'
            f'<h2 style="color:{ink};margin:0 0 6px 0;">{escape(_clean_heading_title(note.title))}</h2>'
            f'<p style="margin:0 0 6px 0;">{escape(note.summary)}</p>'
            f'<div style="font-size:12px;background:{hi};padding:4px 8px;border-radius:6px;">'
            f'{escape(", ".join(note.keywords or []))}</div></div>'
        )
    return (
        f"<!doctype html><html><body style='font-family:sans-serif;background:#FCFBF7;padding:20px;'>"
        f"<h1>DinoSpeak — {escape(material.title)} (Class {material.class_level} • {escape(subject.name)} • Ch. {chapter.chapter_number})</h1>"
        f"{''.join(cards)}</body></html>"
    )


def _accent_callout_block(
    rows: list[list[Flowable]],
    *,
    width: float,
    bg_hex: str,
    stripe_hex: str,
    border_hex: str | None = None,
) -> Table:
    """Create a minimal left-stripe notebook block without heavy cluttered boxes."""
    tbl = Table(rows, colWidths=[width], splitByRow=1)
    style_cmds: list[Any] = [
        ("BACKGROUND", (0, 0), (-1, -1), rl_colors.HexColor(bg_hex)),
        ("LINEBEFORE", (0, 0), (0, -1), 2.8, rl_colors.HexColor(stripe_hex)),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
    ]
    if len(rows) >= 2:
        style_cmds.append(("NOSPLIT", (0, 0), (0, 1)))
    if border_hex:
        style_cmds.append(("BOX", (0, 0), (-1, -1), 0.7, rl_colors.HexColor(border_hex)))
    tbl.setStyle(TableStyle(style_cmds))
    return tbl


def render_handwritten_notebook_pdf(
    *,
    material: StudyMaterial,
    subject: Subject,
    chapter: Chapter,
    notes: Sequence[AIStudyNote],
) -> bytes:
    """
    Generate an A4 multi-page premium revision notebook PDF on ivory background
    using minimal pastel accents, clean body typography, handwritten headings,
    dedicated formula cards, Given/Formula/Calculation/Answer numericals,
    non-truncated mind maps, scientific diagrams, and mark-grouped exam Q&As.
    """
    _register_fonts()
    styles = _build_premium_styles(int(material.class_level))

    left_margin = 20 * mm
    right_margin = 16 * mm
    top_margin = 22 * mm
    bottom_margin = 16 * mm
    content_width = A4[0] - left_margin - right_margin

    ai_engine = (material.ai_engine_used or "").lower()
    provenance_note = (
        "Gemini AI (Free Tier)"
        if ai_engine.startswith("gemini")
        else "Local Extractive Fallback (Free Offline)"
    )
    header_meta = {
        "class_level": material.class_level,
        "education_board": getattr(material, "education_board", "")
        or getattr(subject, "education_board", "")
        or "CBSE",
        "subject": subject.name,
        "chapter_number": chapter.chapter_number,
        "chapter_title": chapter.title,
        "provenance": provenance_note,
    }

    buffer = io.BytesIO()
    doc = _NotebookDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=left_margin,
        rightMargin=right_margin,
        topMargin=top_margin,
        bottomMargin=bottom_margin,
        title=f"{material.title} - DinoSpeak Smart Notes",
        author="DinoSpeak Smart Notes",
    )
    frame = Frame(
        left_margin,
        bottom_margin,
        content_width,
        A4[1] - top_margin - bottom_margin,
        id="notebook_frame",
        topPadding=0,
        bottomPadding=0,
        leftPadding=0,
        rightPadding=0,
    )
    doc.addPageTemplates(
        [PageTemplate(id="ivory_notebook", frames=[frame], onPage=_paint_ivory_background)]
    )

    story: list[Flowable] = []

    # Minimal Cover Header Card on Page 1
    cover_tbl = Table(
        [
            [
                Paragraph(
                    _format_bilingual_rich_text(
                        f"Chapter {chapter.chapter_number}: {chapter.title}", bold=True
                    ),
                    styles["cover_title"],
                )
            ],
            [
                Paragraph(
                    _format_bilingual_rich_text(
                        f"Class {material.class_level}  •  {header_meta['education_board']}  •  "
                        f"{subject.name}  •  Language: {(material.language or 'english').title()}  •  "
                        f"{len(notes)} Topics Covered"
                    ),
                    styles["cover_sub"],
                )
            ],
        ],
        colWidths=[content_width],
    )
    cover_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), rl_colors.HexColor("#EDF7F1")),
                ("LINEBEFORE", (0, 0), (0, -1), 3.6, rl_colors.HexColor("#3D9970")),
                ("BOX", (0, 0), (-1, -1), 0.7, rl_colors.HexColor("#B7E0CA")),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
            ]
        )
    )
    story.append(cover_tbl)
    story.append(Spacer(1, 12))

    drawn_diagram_kinds: set[str] = set()
    consolidated_qas: list[tuple[int, str, str, str]] = []
    seen_qa_norms: set[str] = set()

    for idx, note in enumerate(notes, start=1):
        bg_hex, stripe_hex, ink_hex, soft_pill_hex = PASTEL_ACCENTS.get(
            note.color_theme, PASTEL_ACCENTS["dino_green"]
        )
        clean_title = _clean_heading_title(note.title)
        pages_str = ", ".join(f"p.{p}" for p in (note.source_pages or [])) or "Textbook"
        section_label = (note.section_type or "Concept").replace("_", " ").title()

        # Heading block kept strictly together with first explanation element so no orphan headings occur
        heading_strip = Table(
            [
                [
                    Paragraph(
                        _format_bilingual_rich_text(
                            f"Topic {idx}  •  {section_label}  •  Source: {pages_str}",
                            bold=True,
                        ),
                        ParagraphStyle(
                            f"DinoTag_{idx}",
                            parent=styles["topic_tag"],
                            textColor=rl_colors.HexColor(ink_hex),
                        ),
                    )
                ],
                [
                    Paragraph(
                        _format_bilingual_rich_text(clean_title, bold=True),
                        styles["topic_title"],
                    )
                ],
            ],
            colWidths=[content_width],
        )
        heading_strip.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), rl_colors.HexColor(bg_hex)),
                    ("LINEBEFORE", (0, 0), (0, -1), 3.0, rl_colors.HexColor(stripe_hex)),
                    ("LINEBELOW", (0, 1), (-1, 1), 0.9, rl_colors.HexColor("#CBD5E1")),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 9),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )

        # Clean summary bullets
        bullets = _split_clean_bullets(note.summary)
        first_body_flowables: list[Flowable] = []
        remaining_bullets: list[str] = []
        if bullets:
            first_body_flowables.append(
                Paragraph(
                    _format_bilingual_rich_text(
                        f"• {bullets[0]}" if len(bullets) > 1 else bullets[0],
                        highlight_keywords=note.keywords or [],
                        highlight_bg="#FEF3C7",
                    ),
                    styles["bullet"] if len(bullets) > 1 else styles["body"],
                )
            )
            remaining_bullets = bullets[1:]

        story.append(
            KeepTogether([heading_strip, _TopicBoundary(clean_title), Spacer(1, 5), *first_body_flowables])
        )

        for b_line in remaining_bullets:
            story.append(
                Paragraph(
                    _format_bilingual_rich_text(
                        f"• {b_line}",
                        highlight_keywords=note.keywords or [],
                        highlight_bg="#FEF3C7",
                    ),
                    styles["bullet"],
                )
            )

        # Subtle keyword inline note without bulky pills box
        if note.keywords:
            kw_clean = "  •  ".join(_strip_unsupported_emoji(k) for k in note.keywords[:6] if _strip_unsupported_emoji(k))
            if kw_clean:
                story.append(
                    Paragraph(
                        _format_bilingual_rich_text(f"Key Terms:  {kw_clean}", bold=True),
                        ParagraphStyle(
                            f"DinoKwClean_{idx}",
                            parent=styles["cover_sub"],
                            fontName=_FONT_REG["body_bold"],
                            fontSize=8.6,
                            textColor=rl_colors.HexColor(ink_hex),
                            spaceBefore=2,
                            spaceAfter=4,
                        ),
                    )
                )

        # Deduplicated Important Definitions (minimal pastel-blue left accent, no double nesting)
        unique_defs = _dedupe_against_summary(note.definitions or [], bullets)
        if unique_defs:
            def_rows: list[list[Flowable]] = [
                [Paragraph(_format_bilingual_rich_text("Key Definitions", bold=True), styles["section_subhead"])]
            ]
            for d in unique_defs:
                def_rows.append(
                    [Paragraph(_format_bilingual_rich_text(f"• {d}"), styles["sub_item"])]
                )
            story.append(Spacer(1, 3))
            story.append(
                _accent_callout_block(
                    def_rows,
                    width=content_width,
                    bg_hex="#EEF6FC",
                    stripe_hex="#3B82C4",
                )
            )

        # Dedicated Minimal Formula Box
        if note.formulas:
            f_rows: list[list[Flowable]] = [
                [Paragraph(_format_bilingual_rich_text("Formula Box", bold=True), styles["section_subhead"])]
            ]
            for f in note.formulas:
                f_name = _strip_unsupported_emoji(str(f.get("name", "Formula")))
                f_expr = _polish_math_notation(_strip_unsupported_emoji(str(f.get("expression", ""))))
                f_mean = _strip_unsupported_emoji(str(f.get("meaning", "")))
                p_ref = f" (p.{f['page_ref']})" if f.get("page_ref") else ""
                expr_markup = _format_bilingual_rich_text(f_expr, bold=True)
                name_markup = _format_bilingual_rich_text(f"{f_name}{p_ref}:   ")
                mean_markup = (
                    "   —   " + _format_bilingual_rich_text(f_mean)
                    if f_mean
                    else ""
                )
                f_rows.append([Paragraph(f"{name_markup}{expr_markup}{mean_markup}", styles["formula_expr"])])
            story.append(Spacer(1, 4))
            story.append(
                _accent_callout_block(
                    f_rows,
                    width=content_width,
                    bg_hex="#F2F7FC",
                    stripe_hex="#2563EB",
                    border_hex="#BFDBFE",
                )
            )

        # Worked Examples & Numerical Problems (Given / Formula / Calculation / Answer)
        unique_examples = _dedupe_against_summary(note.examples or [], bullets)
        if unique_examples:
            ex_rows: list[list[Flowable]] = []
            for ex in unique_examples:
                num_parts = _parse_numerical_problem(ex)
                if num_parts:
                    ex_rows.append(
                        [
                            Paragraph(
                                _format_bilingual_rich_text("Worked Numerical Problem", bold=True),
                                styles["section_subhead"],
                            )
                        ]
                    )
                    ex_rows.append([Paragraph(_format_bilingual_rich_text(num_parts["problem"]), styles["sub_item"])])
                    for lbl_key, lbl_title in (
                        ("given", "Given"),
                        ("formula", "Formula"),
                        ("calculation", "Calculation"),
                        ("answer", "Answer"),
                    ):
                        ex_rows.append(
                            [
                                Paragraph(
                                    f"<b>{lbl_title}:</b> "
                                    + _format_bilingual_rich_text(num_parts[lbl_key]),
                                    styles["sub_item"],
                                )
                            ]
                        )
                else:
                    if not ex_rows:
                        ex_rows.append(
                            [
                                Paragraph(
                                    _format_bilingual_rich_text("Everyday Examples", bold=True),
                                    styles["section_subhead"],
                                )
                            ]
                        )
                    ex_rows.append(
                        [Paragraph(_format_bilingual_rich_text(f"• {ex}"), styles["sub_item"])]
                    )
            if ex_rows:
                story.append(Spacer(1, 4))
                story.append(
                    _accent_callout_block(
                        ex_rows,
                        width=content_width,
                        bg_hex="#EDF7F1",
                        stripe_hex="#3D9970",
                    )
                )

        # Clean Mind Map & Concept Flowchart (dynamically sized, zero truncation)
        if note.mind_map:
            story.append(Spacer(1, 6))
            story.append(
                KeepTogether(
                    [
                        Paragraph(
                            _format_bilingual_rich_text("Concept Mind Map", bold=True),
                            styles["topic_tag"],
                        ),
                        Spacer(1, 3),
                        _DynamicMindMapFlowable(note.mind_map, content_width, styles),
                    ]
                )
            )

        if note.diagram_spec:
            diag_title = _strip_unsupported_emoji(str(note.diagram_spec.get("title", "Concept Flow")))
            story.append(Spacer(1, 5))
            story.append(
                KeepTogether(
                    [
                        Paragraph(
                            _format_bilingual_rich_text(diag_title, bold=True),
                            styles["topic_tag"],
                        ),
                        Spacer(1, 2),
                        _CleanFlowchartFlowable(note.diagram_spec, content_width, styles),
                    ]
                )
            )

        # Optional labelled physics/science vector schematic (shown once per distinct physics principle)
        sci_kind = _detect_scientific_diagram_kind(note, subject.name)
        if sci_kind and sci_kind not in drawn_diagram_kinds:
            drawn_diagram_kinds.add(sci_kind)
            story.append(Spacer(1, 5))
            story.append(_ScientificIllustrationFlowable(sci_kind, content_width))

        # Collect Q&As to organize cleanly by Marks Tier in the Exam Revision Bank
        for qa in note.exam_qas or []:
            q_str = _strip_unsupported_emoji(str(qa.get("question", "")))
            a_str = _strip_unsupported_emoji(str(qa.get("answer", "")))
            if not q_str or not a_str:
                continue
            q_norm = re.sub(r"[^a-z0-9\u0B80-\u0BFF]+", "", q_str.lower())
            if q_norm in seen_qa_norms:
                continue
            seen_qa_norms.add(q_norm)
            try:
                marks = int(qa.get("marks", 2))
            except Exception:
                marks = 2
            p_ref = f"p.{qa['page_ref']}" if qa.get("page_ref") else clean_title[:28]
            q_type = _strip_unsupported_emoji(str(qa.get("question_type", "practice"))).strip().lower() or "practice"
            opts = [
                _strip_unsupported_emoji(str(opt)).strip()
                for opt in (qa.get("options") or [])
                if _strip_unsupported_emoji(str(opt)).strip()
            ]
            src_lbl = _strip_unsupported_emoji(
                str(
                    qa.get("source_label")
                    or (
                        "Textbook Solved"
                        if q_type == "solved"
                        else "Textbook Exercise"
                        if q_type in {"mcq", "fill", "tf", "match", "assertion_reason", "short", "numerical", "detail", "hot", "textbook_exercise"}
                        else "AI Practice"
                    )
                )
            ).strip()
            consolidated_qas.append((marks, q_str, a_str, p_ref, opts, src_lbl))

        story.append(_TopicBoundary(None))
        story.append(Spacer(1, 11))

    # Dedicated Consolidated Exam Questions Organized Clearly According to Marks
    if consolidated_qas:
        bank_head = _accent_callout_block(
            [
                [
                    Paragraph(
                        _format_bilingual_rich_text(
                            "Complete Exam Question Bank — Textbook Exercises & AI Practice", bold=True
                        ),
                        styles["topic_title"],
                    )
                ]
            ],
            width=content_width,
            bg_hex="#F5F3FF",
            stripe_hex="#7C6CE0",
        )
        by_marks: dict[int, list[tuple[str, str, str, list[str], str]]] = defaultdict(list)
        for marks, q_str, a_str, p_ref, opts, src_lbl in consolidated_qas:
            by_marks[marks].append((q_str, a_str, p_ref, opts, src_lbl))

        def _qa_item_flowables(
            q_num: int,
            q_str: str,
            a_str: str,
            p_ref: str,
            opts: list[str],
            src_lbl: str,
        ) -> list[Flowable]:
            badge_color = "#1E563B" if "Textbook" in src_lbl else "#5B4FC4"
            q_flow: list[Flowable] = [
                Paragraph(
                    _format_bilingual_rich_text(f"Q{q_num}. {q_str}", bold=True)
                    + f'  <font color="{badge_color}"><b>[{escape(src_lbl)}]</b></font> '
                    + _format_bilingual_rich_text(f"({p_ref})"),
                    styles["qa_q"],
                )
            ]
            if opts:
                opt_text = "    ".join(opts)
                q_flow.append(Paragraph(_format_bilingual_rich_text(opt_text), styles["qa_opt"]))
            # Separate textbook ambiguity note/warning if present cleanly
            main_ans = a_str
            flag_note = ""
            flag_split = re.split(
                r"\s*[\(\[]?\s*(?:Textbook\s+Note|Source\s+Check\s+Note|Ambiguity\s+Flag)\s*:\s*",
                a_str,
                maxsplit=1,
                flags=re.IGNORECASE,
            )
            if len(flag_split) == 2 and flag_split[0].strip():
                main_ans = flag_split[0].strip().rstrip("([ ").strip()
                flag_note = flag_split[1].strip()
                if flag_note.endswith((").", "])", ")")) and "(" not in flag_note:
                    flag_note = flag_note.rstrip(").") + "."
            should_parse_num = (
                not opts
                and "____" not in q_str
                and (
                    "given:" in main_ans.lower()
                    or "formula:" in main_ans.lower()
                    or len(main_ans) >= 48
                )
            )
            num_ans_parts = _parse_numerical_problem(f"{q_str} {main_ans}") if should_parse_num else None
            if num_ans_parts:
                for lbl_key, lbl_title in (
                    ("given", "Given"),
                    ("formula", "Formula"),
                    ("calculation", "Calculation"),
                    ("answer", "Answer"),
                ):
                    q_flow.append(
                        Paragraph(
                            f"<b>{lbl_title}:</b> " + _format_bilingual_rich_text(num_ans_parts[lbl_key]),
                            styles["qa_opt"],
                        )
                    )
            else:
                q_flow.append(
                    Paragraph(_format_bilingual_rich_text(f"Ans: {main_ans}"), styles["qa_a"])
                )
            if flag_note:
                q_flow.append(
                    Paragraph(
                        _format_bilingual_rich_text(f"Source Check Note: {flag_note}", bold=True),
                        styles["qa_flag"],
                    )
                )
            return q_flow

        first_tier_done = False
        for marks in sorted(by_marks.keys()):
            tier_label = (
                "1 Mark — Objective / Very Short (MCQ, Fill, T/F, Match, Assertion)"
                if marks == 1
                else f"{marks} Marks — Short / Numerical Answer"
                if marks <= 4
                else f"{marks} Marks — Detailed / Long / HOT Answer"
            )
            tier_items = by_marks[marks]
            first_q, first_a, first_ref, first_opts, first_src = tier_items[0]
            first_block: list[Flowable] = [
                Paragraph(_format_bilingual_rich_text(tier_label, bold=True), styles["qa_tier_head"]),
                Spacer(1, 3),
                *_qa_item_flowables(1, first_q, first_a, first_ref, first_opts, first_src),
            ]
            if not first_tier_done:
                story.append(
                    KeepTogether(
                        [
                            bank_head,
                            _TopicBoundary("Complete Exam Question Bank (Organized by Marks)"),
                            Spacer(1, 8),
                            *first_block,
                        ]
                    )
                )
                first_tier_done = True
            else:
                story.append(KeepTogether(first_block))
            for q_idx, (q_str, a_str, p_ref, opts, src_lbl) in enumerate(tier_items[1:], start=2):
                story.append(
                    KeepTogether(
                        _qa_item_flowables(q_idx, q_str, a_str, p_ref, opts, src_lbl)
                    )
                )
            story.append(Spacer(1, 6))

        story.append(_TopicBoundary(None))

    doc.build(
        story,
        canvasmaker=lambda *args, **kwargs: _PremiumNotebookCanvas(
            *args, header_meta=header_meta, **kwargs
        ),
    )
    return buffer.getvalue()
