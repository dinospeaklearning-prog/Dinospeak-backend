from dataclasses import dataclass, field
import re
from statistics import median
from typing import Any

import pymupdf as fitz

MULTI_SPACE_RE = re.compile(r"[ \t\u00a0\u2000-\u200b\ufeff]+")
CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
FORMULA_HINT_RE = re.compile(
    r"(?:[A-Za-z0-9\)\]]\s*=\s*[A-Za-z0-9\(\[]|[A-Za-z]+\s*[→∝]\s*[A-Za-z]+|\b[A-Z][a-z]?\d+(?:[A-Z][a-z]?\d*)*\b|[∑∫√∆±×÷≤≥≠≈²³∝∞τ])"
)
NUMBERED_HEADING_RE = re.compile(
    r"^(?:(?i:chapter|unit|lesson)\s+\d+[:.\-\s]*.*|\d+(?:\.\d+){1,3}[\.\s]+\S.*|\d+\.\s+[A-Z\u0B80-\u0BFF]\S.*|(?:I|II|III|IV|V|VI|VII|VIII|IX|X)\.\s+[A-Z]\S.*)$"
)
TITLE_CASE_HEADING_RE = re.compile(
    r"^[A-Z\u0B80-\u0BFF][A-Za-z0-9\u0B80-\u0BFF\s,\-&\(\)/:]{2,72}$"
)
NON_HEADING_PREFIX_RE = re.compile(
    r"^(?:figure\s+\d|fig\.?\s*\d|table\s+\d|case\s+\d|example\s*\d*:|activity\s+\d|problem\s*\d*:|solved\s+problem|note:|in\s+the\s+previous|human\s+beings\s+are|let\s+us\s+|one\s+answer\s+|this\s+law\s+|you\s+have\s+|[a-d]\)\s|\d+\)\s|(?-i:\d+\.\s+[a-z]))",
    re.IGNORECASE,
)
PROSE_CONNECTOR_RE = re.compile(
    r"\b(?:deals with|is defined as|is called|are called|which are at|because|therefore|however|states that|continues to be|acting on a|proportional to|measured by the|produces or tries|stops or tries|changes or tries)\b",
    re.IGNORECASE,
)


def _clean_pdf_line(raw: str) -> str:
    no_ctrl = CONTROL_CHAR_RE.sub("", raw or "")
    return MULTI_SPACE_RE.sub(" ", no_ctrl).strip()


@dataclass
class ExtractedPageInfo:
    page_number: int
    text: str
    char_count: int
    has_images: bool
    is_scanned: bool
    unreadable: bool = False
    headings: list[dict[str, Any]] = field(default_factory=list)
    formulas: list[str] = field(default_factory=list)
    tables: list[str] = field(default_factory=list)
    exercises: list[str] = field(default_factory=list)
    figures: list[str] = field(default_factory=list)
    rendered_png_bytes: bytes | None = None

    def to_metadata_dict(self) -> dict[str, Any]:
        return {
            "page_number": self.page_number,
            "text": self.text,
            "char_count": self.char_count,
            "has_images": self.has_images,
            "is_scanned": self.is_scanned,
            "unreadable": self.unreadable,
            "headings": self.headings,
            "formulas": self.formulas,
            "tables": self.tables,
            "exercises": self.exercises,
            "figures": self.figures,
        }


@dataclass
class PdfExtractionResult:
    page_count: int
    processed_page_count: int
    combined_text: str
    pages: list[ExtractedPageInfo]
    heading_inventory: list[dict[str, Any]]
    is_scanned_pdf: bool
    rendered_page_count: int
    unreadable_pages: list[int] = field(default_factory=list)


def _detect_formula_lines(lines: list[str]) -> list[str]:
    found: list[str] = []
    for line in lines:
        trimmed = line.strip()
        if 4 <= len(trimmed) <= 140 and FORMULA_HINT_RE.search(trimmed):
            if trimmed not in found:
                found.append(trimmed)
    return found[:12]


def _looks_like_genuine_heading(
    clean_h: str,
    *,
    max_sz: float,
    body_size: float,
    is_bold: bool,
) -> bool:
    alpha_count = sum(1 for ch in clean_h if ch.isalpha())
    if alpha_count < 4 or len(clean_h) > 78:
        return False
    if clean_h.isdigit() or clean_h.endswith((".", ",", ";", "(")):
        return False
    if NON_HEADING_PREFIX_RE.match(clean_h):
        return False
    if PROSE_CONNECTOR_RE.search(clean_h):
        return False
    if any(sym in clean_h for sym in ("=", "<", ">", "/", "∝", "²", "³", "–1", "-1")):
        return False
    if FORMULA_HINT_RE.search(clean_h):
        return False
    if clean_h.lower() in {"link", "steps", "page", "figure", "table", "glossary", "solution", "answer"}:
        return False
    # Inline definition like "Statics: It deals with..." has full sentence after colon
    if ":" in clean_h:
        _, _, after = clean_h.partition(":")
        if len(after.split()) > 3:
            return False

    looks_numbered = bool(NUMBERED_HEADING_RE.match(clean_h))
    if looks_numbered and len(clean_h.split()) <= 11:
        return True

    words = clean_h.split()
    larger_font = max_sz >= body_size + 1.8 and len(words) <= 9
    all_caps_short = clean_h.isupper() and len(words) <= 6 and alpha_count >= 5
    bold_standalone = is_bold and max_sz >= body_size + 0.5 and len(words) <= 6 and len(words) >= 2
    return larger_font or all_caps_short or bold_standalone


_EXERCISE_MARKER_RE = re.compile(
    r"^(?:solved\s+problems?|(?:I|II|III|IV|V|VI|VII|VIII|IX|X)\.\s+[A-Z].{2,65})$",
    re.IGNORECASE,
)
_FIGURE_MARKER_RE = re.compile(
    r"^(?:figure|fig\.?|table)\s+\d+(?:\.\d+)*\b[^\n]{0,80}",
    re.IGNORECASE,
)


def _detect_exercises(lines: list[str]) -> list[str]:
    found: list[str] = []
    for ln in lines:
        trimmed = ln.strip()
        if _EXERCISE_MARKER_RE.match(trimmed) and trimmed not in found:
            found.append(trimmed[:90])
    return found[:12]


def _detect_figures(lines: list[str]) -> list[str]:
    found: list[str] = []
    for ln in lines:
        trimmed = ln.strip()
        if _FIGURE_MARKER_RE.match(trimmed) and trimmed not in found:
            found.append(trimmed[:100])
    return found[:10]


def _column_sort_key(
    bbox: tuple[float, float, float, float],
    page_w: float,
    page_h: float,
    is_two_col: bool,
) -> tuple[int, float, float]:
    """Order multi-column textbook blocks Left-Column top-down then Right-Column top-down."""
    x0, y0, x1, _ = bbox
    if not is_two_col:
        return (1, y0, x0)
    mid_x = page_w * 0.49
    width = x1 - x0
    if y0 < page_h * 0.13 and width > page_w * 0.50:
        return (0, y0, x0)
    if width > page_w * 0.58:
        return (3 if y0 > page_h * 0.72 else 0, y0, x0)
    if x0 < mid_x and x1 <= page_w * 0.57:
        return (1, y0, x0)
    if x0 >= page_w * 0.43:
        return (2, y0, x0)
    return (1, y0, x0)


def _is_two_column_page(bboxes: list[tuple[float, float, float, float]], page_w: float, page_h: float) -> bool:
    mid_x = page_w * 0.49
    left_y: list[float] = []
    right_y: list[float] = []
    for x0, y0, x1, _ in bboxes:
        if (x1 - x0) > page_w * 0.56 or y0 < page_h * 0.10 or y0 > page_h * 0.92:
            continue
        if x1 <= page_w * 0.56 and x0 < mid_x:
            left_y.append(y0)
        elif x0 >= page_w * 0.44:
            right_y.append(y0)
    if len(left_y) < 2 or len(right_y) < 2:
        return False
    # Confirm true vertical overlap between left and right columns
    return min(right_y) < max(left_y) and min(left_y) < max(right_y)


def _extract_column_aware_page_text(page: Any) -> str:
    """Extract clean textbook lines preserving two-column Left-then-Right reading flow."""
    raw_blocks = page.get_text("blocks") or []
    text_blocks = [
        (tuple(b[:4]), str(b[4]))
        for b in raw_blocks
        if len(b) >= 7 and int(b[6]) == 0 and _clean_pdf_line(str(b[4]))
    ]
    if not text_blocks:
        return page.get_text("text") or ""

    page_w = float(getattr(page.rect, "width", 595.0) or 595.0)
    page_h = float(getattr(page.rect, "height", 842.0) or 842.0)
    two_col = _is_two_column_page([bb for bb, _ in text_blocks], page_w, page_h)
    ordered = sorted(
        text_blocks,
        key=lambda item: _column_sort_key(item[0], page_w, page_h, two_col),
    )
    return "\n".join(txt.strip() for _, txt in ordered if txt.strip())


def _extract_page_headings(page: Any, page_no: int, clean_lines: list[str]) -> list[dict[str, Any]]:
    """Identify genuine textbook headings and subheadings from PDF font metrics & column order."""
    found: list[dict[str, Any]] = []
    seen_lower: set[str] = set()

    try:
        page_dict = page.get_text("dict") or {}
        sizes: list[float] = []
        span_lines: list[tuple[str, float, bool]] = []
        text_dict_blocks = [
            b for b in (page_dict.get("blocks") or []) if b.get("type") == 0 and b.get("bbox")
        ]
        page_w = float(getattr(page.rect, "width", 595.0) or 595.0)
        page_h = float(getattr(page.rect, "height", 842.0) or 842.0)
        two_col = _is_two_column_page(
            [tuple(b["bbox"]) for b in text_dict_blocks], page_w, page_h
        )
        ordered_blocks = sorted(
            text_dict_blocks,
            key=lambda b: _column_sort_key(tuple(b["bbox"]), page_w, page_h, two_col),
        )
        for block in ordered_blocks:
            block_lines: list[tuple[str, float, bool]] = []
            for line in block.get("lines", []):
                spans = line.get("spans", [])
                if not spans:
                    continue
                line_text = _clean_pdf_line("".join(str(s.get("text", "")) for s in spans))
                if not line_text or len(line_text) > 95:
                    continue
                max_sz = max(float(s.get("size", 10.0)) for s in spans)
                is_bold = any(bool(int(s.get("flags", 0)) & 16) for s in spans)
                sizes.append(max_sz)
                block_lines.append((line_text, max_sz, is_bold))

            # Merge 2-line (or 3-line) wrapped numbered or display headings within the same block
            if (
                2 <= len(block_lines) <= 3
                and NUMBERED_HEADING_RE.match(block_lines[0][0])
                and abs(block_lines[0][1] - block_lines[1][1]) <= 0.8
                and all(len(bl[0].split()) <= 6 and not bl[0].endswith(".") for bl in block_lines[1:])
            ):
                merged = " ".join(bl[0] for bl in block_lines).strip()
                span_lines.append((merged, block_lines[0][1], block_lines[0][2]))
            else:
                span_lines.extend(block_lines)

        # Merge adjacent same-size uppercase/numbered heading lines even across consecutive blocks
        merged_span_lines: list[tuple[str, float, bool]] = []
        i = 0
        while i < len(span_lines):
            t1, sz1, b1 = span_lines[i]
            if i + 1 < len(span_lines):
                t2, sz2, b2 = span_lines[i + 1]
                should_merge = (
                    abs(sz1 - sz2) <= 0.8
                    and b1 == b2
                    and NUMBERED_HEADING_RE.match(t1)
                    and len(t2.split()) <= 5
                    and not NUMBERED_HEADING_RE.match(t2)
                    and not t2.endswith(".")
                    and not PROSE_CONNECTOR_RE.search(t2)
                    and (t1.isupper() == t2.isupper() or t1.rstrip().lower().endswith(("of", "to", "for", "and", "in", "by", "due")))
                )
                if should_merge:
                    merged_span_lines.append((f"{t1} {t2}".strip(), sz1, b1))
                    i += 2
                    continue
            merged_span_lines.append((t1, sz1, b1))
            i += 1

        body_size = median(sizes) if sizes else 11.0
        for line_text, max_sz, is_bold in merged_span_lines:
            clean_h = _clean_pdf_line(line_text).strip(" :•-")
            if not _looks_like_genuine_heading(
                clean_h, max_sz=max_sz, body_size=body_size, is_bold=is_bold
            ):
                continue
            key = clean_h.lower()
            if key not in seen_lower and not any(existing.startswith(key) for existing in seen_lower):
                seen_lower.add(key)
                level = (
                    1
                    if (
                        max_sz >= body_size + 3.0
                        or (NUMBERED_HEADING_RE.match(clean_h) and "." not in clean_h.split()[0].rstrip("."))
                    )
                    else 2
                )
                found.append({"heading": clean_h[:120], "level": level, "page": page_no})
    except Exception:
        pass

    # Fallback check only for explicit numbered sections not already captured in merged blocks
    for line in clean_lines:
        clean_h = _clean_pdf_line(line).strip(" :•-")
        if (
            NUMBERED_HEADING_RE.match(clean_h)
            and 4 <= len(clean_h) <= 78
            and len(clean_h.split()) <= 10
            and not clean_h.endswith(".")
            and not NON_HEADING_PREFIX_RE.match(clean_h)
            and not PROSE_CONNECTOR_RE.search(clean_h)
        ):
            key = clean_h.lower()
            if key not in seen_lower and not any(existing.startswith(key) for existing in seen_lower):
                seen_lower.add(key)
                found.append({"heading": clean_h[:120], "level": 2, "page": page_no})

    return found[:8]


def build_heading_inventory(pages: list[ExtractedPageInfo]) -> list[dict[str, Any]]:
    """Build deduplicated ordered heading & subheading inventory filtering repeating page headers & partial wraps."""
    header_counts: dict[str, int] = {}
    for page in pages:
        top_lines = [_clean_pdf_line(ln) for ln in (page.text or "").splitlines()[:4] if ln.strip()]
        seen_on_page: set[str] = set()
        for ln in top_lines:
            norm = re.sub(r"[^a-z0-9\u0B80-\u0BFF]+", " ", ln.lower()).strip()
            if norm and not norm.isdigit() and norm not in seen_on_page:
                seen_on_page.add(norm)
                header_counts[norm] = header_counts.get(norm, 0) + 1
    repeated_headers = {k for k, cnt in header_counts.items() if cnt >= 3}

    raw_candidates: list[tuple[str, str, int, int]] = []
    seen_norm: set[str] = set()
    for page in pages:
        for item in page.headings:
            raw_h = _clean_pdf_line(str(item.get("heading", "")))
            norm = re.sub(r"[^a-z0-9\u0B80-\u0BFF]+", " ", raw_h.lower()).strip()
            if len(norm) < 4 or norm in seen_norm or norm in repeated_headers:
                continue
            seen_norm.add(norm)
            raw_candidates.append(
                (raw_h, norm, int(item.get("level", 2)), int(item.get("page", page.page_number)))
            )

    # Drop truncated half-line duplicates (e.g. keep "1 4 newton s laws of motion", drop "1 4 newton s laws of")
    all_norms = [c[1] for c in raw_candidates]
    inventory: list[dict[str, Any]] = []
    for raw_h, norm, lvl, pno in raw_candidates:
        if any(other != norm and other.startswith(norm + " ") for other in all_norms):
            continue
        inventory.append(
            {
                "id": f"h{len(inventory) + 1}",
                "heading": raw_h,
                "level": lvl,
                "page": pno,
                "covered": False,
            }
        )
    return inventory


def extract_pdf_with_pymupdf(
    file_bytes: bytes,
    *,
    render_scanned_pages: bool = True,
    max_rendered_pages: int = 100,
) -> PdfExtractionResult:
    """
    Parse ALL pages of an uploaded PDF using PyMuPDF (fitz):
    - Extracts page-numbered text, ordered headings/subheadings, tables, and formulas.
    - Detects unreadable pages explicitly instead of silently skipping them.
    - Renders image-only/scanned pages to PNGs so multimodal Gemini OCR can analyze them.
    """
    if not file_bytes.startswith(b"%PDF-"):
        raise ValueError("Uploaded file is not a valid PDF document.")

    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        raise ValueError("Unable to read PDF file. It may be corrupted.") from exc

    try:
        if doc.needs_pass:
            raise ValueError(
                "Password-protected PDFs are not supported. Upload an unlocked PDF."
            )

        page_count = doc.page_count
        if page_count == 0:
            raise ValueError("The uploaded PDF has no pages.")

        pages_info: list[ExtractedPageInfo] = []
        text_sections: list[str] = []
        rendered_count = 0
        scanned_pages = 0
        unreadable_pages: list[int] = []
        dpi = 150 if page_count <= 30 else 120

        for idx in range(page_count):
            page_no = idx + 1
            try:
                page = doc.load_page(idx)
                raw_text = _extract_column_aware_page_text(page)
                normalized_lines = [_clean_pdf_line(line) for line in raw_text.splitlines()]
                clean_lines = [line for line in normalized_lines if line]
                page_text = "\n".join(clean_lines)

                images = page.get_images(full=False)
                has_images = len(images) > 0
                is_scanned = len(page_text) < 35 and (has_images or len(page_text) == 0)

                table_summaries: list[str] = []
                try:
                    finder = page.find_tables()
                    for tbl in getattr(finder, "tables", [])[:4]:
                        rows = tbl.extract() or []
                        if rows:
                            preview_rows = [
                                " | ".join(str(cell or "").strip() for cell in r)
                                for r in rows[:6]
                            ]
                            table_summaries.append(" ; ".join(preview_rows))
                except Exception:
                    pass

                formulas = _detect_formula_lines(clean_lines)
                headings = _extract_page_headings(page, page_no, clean_lines)
                exercises = _detect_exercises(clean_lines)
                figures = _detect_figures(clean_lines)
                png_bytes: bytes | None = None
                unreadable = False

                if is_scanned:
                    scanned_pages += 1
                    if render_scanned_pages and rendered_count < max_rendered_pages:
                        pix = page.get_pixmap(dpi=dpi)
                        png_bytes = pix.tobytes("png")
                        rendered_count += 1
                    elif not page_text and not has_images:
                        unreadable = True
                        unreadable_pages.append(page_no)
            except Exception:
                page_text = ""
                has_images = False
                is_scanned = False
                unreadable = True
                headings = []
                formulas = []
                table_summaries = []
                exercises = []
                figures = []
                png_bytes = None
                unreadable_pages.append(page_no)

            pages_info.append(
                ExtractedPageInfo(
                    page_number=page_no,
                    text=page_text,
                    char_count=len(page_text),
                    has_images=has_images,
                    is_scanned=is_scanned,
                    unreadable=unreadable,
                    headings=headings,
                    formulas=formulas,
                    tables=table_summaries,
                    exercises=exercises,
                    figures=figures,
                    rendered_png_bytes=png_bytes,
                )
            )
            if page_text:
                text_sections.append(f"[Page {page_no}]\n{page_text}")
            elif is_scanned:
                text_sections.append(
                    f"[Page {page_no}]\n[Scanned page rendered to PNG ({rendered_count}) — Gemini Vision OCR ready]"
                )
            elif unreadable:
                text_sections.append(f"[Page {page_no}]\n[Unreadable page detected]")

        combined = MULTI_NEWLINE_RE.sub("\n\n", "\n\n".join(text_sections)).strip()
        is_scanned_pdf = scanned_pages > 0 and scanned_pages >= max(1, page_count // 2)
        heading_inventory = build_heading_inventory(pages_info)

        if not combined and rendered_count == 0:
            raise ValueError("No readable text or scanned page images found in this PDF.")

        return PdfExtractionResult(
            page_count=page_count,
            processed_page_count=page_count - len(unreadable_pages),
            combined_text=combined,
            pages=pages_info,
            heading_inventory=heading_inventory,
            is_scanned_pdf=is_scanned_pdf,
            rendered_page_count=rendered_count,
            unreadable_pages=unreadable_pages,
        )
    finally:
        doc.close()


def save_rendered_page_images(
    pages: list[ExtractedPageInfo],
    *,
    rendered_dir: Path | Any,
    material_id: int,
) -> list[str]:
    """Save rendered PNG images for scanned PDF pages into private admin storage."""
    from pathlib import Path

    mat_dir = Path(rendered_dir) / f"material_{material_id}"
    mat_dir.mkdir(parents=True, exist_ok=True)
    saved: list[str] = []
    for p in pages:
        if p.rendered_png_bytes:
            target = mat_dir / f"page_{p.page_number:03d}.png"
            target.write_bytes(p.rendered_png_bytes)
            saved.append(str(target))
    return saved
