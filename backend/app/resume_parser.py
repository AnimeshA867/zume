import io
import logging
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import docx
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph
import pdfplumber
import phonenumbers

from models import (
    CandidateProfile,
    CertificationEntry,
    ContactInfo,
    CustomSection,
    Education,
    EducationEntry,
    ExperienceEntry,
    ParseResumeResponse,
    PersonalInfo,
    ProjectEntry,
    ResumeInfo,
    ResumeSection,
    WorkExperience,
)

logger = logging.getLogger(__name__)

# Support ASCII and Unicode bullet glyphs emitted by Word, Google Docs, and LaTeX PDFs.
BULLET_PREFIX_RE = re.compile(
    r"^\s*(?:[\u2022\u25cf\u25cb\u25e6\u25aa\u25a0\u25c6\u2756\u2023\u2219\u27a2\u27a4\-\*–—>]+)\s+"
)
ANY_LEADING_BULLET_RE = re.compile(
    r"^\s*[\u2022\u25cf\u25cb\u25e6\u25aa\u25a0\u25c6\u2756\u2023\u2219\u27a2\u27a4]+"
)

_MONTH_PATTERN = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
_DATE_POINT = rf"(?:{_MONTH_PATTERN}\s+\d{{4}}|\d{{1,2}}/\d{{4}}|(?:19|20)\d{{2}})"
_END_DATE_POINT = rf"(?:{_DATE_POINT}|present|current|now)"

DATE_RANGE_RE = re.compile(
    rf"{_DATE_POINT}\s*(?:[-–—]|to)\s*{_END_DATE_POINT}",
    re.IGNORECASE,
)
SINGLE_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")

CANONICAL_SECTION_ALIASES: Dict[str, List[str]] = {
    "summary": [
        "summary",
        "professional summary",
        "executive summary",
        "profile",
        "professional profile",
        "objective",
        "career objective",
        "about me",
        "overview",
    ],
    "experience": [
        "experience",
        "work experience",
        "professional experience",
        "employment",
        "employment history",
        "work history",
        "career history",
        "professional background",
        "relevant experience",
    ],
    "education": [
        "education",
        "academic background",
        "educational background",
        "academic qualifications",
        "degrees",
    ],
    "projects": [
        "projects",
        "personal projects",
        "notable projects",
        "key projects",
        "academic projects",
        "selected projects",
    ],
    "skills": [
        "skills",
        "technical skills",
        "core competencies",
        "areas of expertise",
        "technologies",
        "proficiencies",
        "technical proficiencies",
        "skills & tools",
        "skills and tools",
    ],
    "certifications": [
        "certifications",
        "certificates",
        "licenses",
        "licenses & certifications",
        "licenses and certifications",
        "professional certifications",
    ],
    "languages": [
        "languages",
        "language skills",
        "linguistic abilities",
    ],
}

SECONDARY_SECTION_TITLES: Dict[str, str] = {
    "awards": "Awards",
    "honors": "Honors",
    "awards & honors": "Awards & Honors",
    "awards and honors": "Awards & Honors",
    "honors & awards": "Honors & Awards",
    "publications": "Publications",
    "volunteer": "Volunteer Experience",
    "volunteer experience": "Volunteer Experience",
    "volunteering": "Volunteer Experience",
    "leadership": "Leadership",
    "activities": "Activities",
    "extracurricular activities": "Extracurricular Activities",
    "interests": "Interests",
    "references": "References",
}

ROLE_KEYWORDS = (
    "engineer",
    "developer",
    "manager",
    "director",
    "lead",
    "analyst",
    "architect",
    "designer",
    "intern",
    "consultant",
    "specialist",
    "scientist",
    "coordinator",
    "officer",
    "vp",
    "head",
    "administrator",
    "associate",
    "programmer",
    "researcher",
    "instructor",
)

COMPANY_KEYWORDS = (
    "inc",
    "llc",
    "corp",
    "ltd",
    "pvt",
    "private",
    "limited",
    "technologies",
    "technology",
    "systems",
    "solutions",
    "labs",
    "studio",
    "group",
    "company",
    "partners",
    "co.",
    "startup",
    "bpo",
)

DEGREE_KEYWORDS = (
    "bachelor",
    "master",
    "phd",
    "ph.d",
    "doctorate",
    "associate",
    "diploma",
    "high school",
    "b.s.",
    "b.s",
    "bs ",
    "m.s.",
    "m.s",
    "ms ",
    "b.a.",
    "b.a",
    "m.a.",
    "m.a",
    "b.sc",
    "m.sc",
    "b.tech",
    "m.tech",
    "b.e.",
    "m.e.",
    "mba",
    "md",
    "jd",
)

INSTITUTION_KEYWORDS = (
    "university",
    "college",
    "institute",
    "school",
    "academy",
    "polytechnic",
)

# Match any short skill category label like "DevOps & Cloud:" or "System & Version Control:"
SKILL_CATEGORY_PREFIX_RE = re.compile(
    r"^[A-Za-z][A-Za-z0-9 &/\-]{1,40}:\s*"
)


def _strip_bullet(line: str) -> str:
    stripped = BULLET_PREFIX_RE.sub("", line.strip())
    stripped = ANY_LEADING_BULLET_RE.sub("", stripped)
    return stripped.strip()


def _is_bullet(line: str) -> bool:
    s = line.strip()
    return bool(BULLET_PREFIX_RE.match(s) or ANY_LEADING_BULLET_RE.match(s))


def _split_outside_parens(text: str, seps: str = ",;|•\t") -> List[str]:
    """Split text on separator chars only when parenthesis depth is zero."""
    parts: List[str] = []
    buf: List[str] = []
    depth = 0
    for ch in text:
        if ch in "([":
            depth += 1
            buf.append(ch)
        elif ch in ")]":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif depth == 0 and ch in seps:
            token = "".join(buf).strip()
            if token:
                parts.append(token)
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def _split_pipe_outside_parens(text: str) -> List[str]:
    """Split header lines on |, •, or standalone — outside parentheses."""
    parts: List[str] = []
    buf: List[str] = []
    depth = 0
    i = 0
    while i < len(text):
        ch = text[i]
        if ch in "([":
            depth += 1
            buf.append(ch)
        elif ch in ")]":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif depth == 0 and ch in ("|", "•", "—"):
            seg = "".join(buf).strip()
            if seg:
                parts.append(seg)
            buf = []
        elif depth == 0 and text[i : i + 3] == " – ":
            seg = "".join(buf).strip()
            if seg:
                parts.append(seg)
            buf = []
            i += 2
        else:
            buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def _normalize_text(text: str) -> str:
    """Normalize ligatures, non-breaking spaces, and line endings without altering meaning."""
    replacements = {
        "\ufb01": "fi",
        "\ufb02": "fl",
        "\ufb00": "ff",
        "\ufb03": "ffi",
        "\ufb04": "ffl",
        "\u00a0": " ",
        "\r\n": "\n",
        "\r": "\n",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text


def _build_heading_lookup() -> Dict[str, Tuple[str, str]]:
    """Map lowercased heading phrase -> (canonical_key_or_custom, display_title)."""
    lookup: Dict[str, Tuple[str, str]] = {}
    for canonical, aliases in CANONICAL_SECTION_ALIASES.items():
        for alias in aliases:
            lookup[alias] = (canonical, alias.title())
    for alias, title in SECONDARY_SECTION_TITLES.items():
        lookup[alias] = (f"custom:{alias}", title)
    return lookup


HEADING_LOOKUP = _build_heading_lookup()


class ResumeParser:
    """Deterministic, local multi-format resume parser (PDF, DOCX, TXT).

    Strictly preserves verified candidate facts and never invents missing fields.
    """

    EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
    LINKEDIN_RE = re.compile(
        r"(?:https?://)?(?:www\.)?linkedin\.com/in/([A-Za-z0-9\-_%]+)",
        re.IGNORECASE,
    )
    GITHUB_RE = re.compile(
        r"(?:https?://)?(?:www\.)?github\.com/([A-Za-z0-9\-_]+)",
        re.IGNORECASE,
    )
    URL_RE = re.compile(
        r"(?:https?://)?(?:www\.)?[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+(?:/[^\s|,;()]*)?",
        re.IGNORECASE,
    )
    LOCATION_RE = re.compile(
        r"\b([A-Z][A-Za-z0-9.\- ]{1,35},\s*(?:[A-Z]{2}|[A-Z][A-Za-z.\- ,]{2,35}))\b"
    )

    def extract_text_from_bytes(
        self, content: bytes, filename: str
    ) -> Tuple[str, str, List[str]]:
        """Extract raw text from PDF, DOCX, or TXT bytes."""
        if not content:
            raise ValueError("Uploaded file is empty.")

        ext = Path(filename).suffix.lower()
        warnings: List[str] = []

        if ext == ".pdf":
            source_format = "pdf"
            pages: List[str] = []
            with pdfplumber.open(io.BytesIO(content)) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text(x_tolerance=2, y_tolerance=3)
                    if page_text:
                        pages.append(page_text)
            raw_text = "\n".join(pages)
            if not raw_text.strip():
                warnings.append(
                    "No selectable text was found in this PDF. It may be a scanned image; "
                    "please upload a text-based PDF, DOCX, or TXT file, or enter details manually."
                )

        elif ext == ".docx":
            source_format = "docx"
            doc = docx.Document(io.BytesIO(content))
            chunks: List[str] = []
            for child in doc.element.body.iterchildren():
                if isinstance(child, CT_P):
                    para = Paragraph(child, doc)
                    text = para.text.strip()
                    if text:
                        chunks.append(text)
                elif isinstance(child, CT_Tbl):
                    table = Table(child, doc)
                    for row in table.rows:
                        seen_cells = set()
                        row_parts: List[str] = []
                        for cell in row.cells:
                            if id(cell._tc) in seen_cells:
                                continue
                            seen_cells.add(id(cell._tc))
                            cell_text = " | ".join(
                                line.strip()
                                for line in cell.text.splitlines()
                                if line.strip()
                            )
                            if cell_text:
                                row_parts.append(cell_text)
                        if row_parts:
                            chunks.append(" | ".join(row_parts))
            raw_text = "\n".join(chunks)
            if not raw_text.strip():
                warnings.append("No text content was found in this DOCX file.")

        elif ext == ".txt":
            source_format = "txt"
            try:
                raw_text = content.decode("utf-8")
            except UnicodeDecodeError:
                raw_text = content.decode("latin-1", errors="replace")
            if not raw_text.strip():
                warnings.append("This TXT file contains no readable text.")
        else:
            raise ValueError(
                f"Unsupported file format '{ext or 'unknown'}'. Supported formats: .pdf, .docx, .txt"
            )

        return _normalize_text(raw_text).strip(), source_format, warnings

    def _match_section_heading(
        self, line: str, current_key: Optional[str] = None
    ) -> Optional[Tuple[str, str, Optional[str]]]:
        """Return (section_key, display_title, inline_remainder) if line is a genuine heading."""
        stripped = line.strip()
        if not stripped:
            return None
        if _is_bullet(stripped) or stripped.endswith("."):
            return None
        if len(stripped) > 60 and ":" not in stripped:
            return None

        candidate = stripped.rstrip(":").strip().lower()
        candidate = re.sub(r"^[\-_=~•|]+\s*|\s*[\-_=~•|]+$", "", candidate).strip()
        candidate = re.sub(r"\s+", " ", candidate)
        if candidate in HEADING_LOOKUP and len(candidate.split()) <= 5:
            key, title = HEADING_LOOKUP[candidate]
            if current_key == "skills" and key == "languages" and stripped.endswith(":"):
                return None
            return key, title, None

        if ":" in stripped:
            prefix, remainder = stripped.split(":", 1)
            prefix_norm = re.sub(r"\s+", " ", prefix.strip().lower())
            if prefix_norm in HEADING_LOOKUP and len(prefix_norm.split()) <= 4:
                key, title = HEADING_LOOKUP[prefix_norm]
                if current_key == "skills" and key in ("languages", "skills"):
                    return None
                return key, title, remainder.strip() or None

        return None

    def segment_sections(
        self, text: str
    ) -> Tuple[List[str], Dict[str, List[str]], Dict[str, Tuple[str, List[str]]], List[str]]:
        """Split resume text into header lines, canonical sections, and custom sections."""
        header_lines: List[str] = []
        canonical_sections: Dict[str, List[str]] = {}
        custom_sections: Dict[str, Tuple[str, List[str]]] = {}
        detected_order: List[str] = []

        current_key: Optional[str] = None

        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                continue

            heading = self._match_section_heading(line, current_key)
            if heading:
                key, title, inline_remainder = heading
                current_key = key
                if key not in detected_order:
                    detected_order.append(key)
                if key.startswith("custom:"):
                    if key not in custom_sections:
                        custom_sections[key] = (title, [])
                    if inline_remainder:
                        custom_sections[key][1].append(inline_remainder)
                else:
                    if key not in canonical_sections:
                        canonical_sections[key] = []
                    if inline_remainder:
                        canonical_sections[key].append(inline_remainder)
                continue

            if current_key is None:
                header_lines.append(line)
            elif current_key.startswith("custom:"):
                custom_sections[current_key][1].append(line)
            else:
                canonical_sections[current_key].append(line)

        return header_lines, canonical_sections, custom_sections, detected_order

    def _extract_phone(self, text: str) -> str:
        """Extract a phone number if present without fabricating digits."""
        for leniency in (phonenumbers.Leniency.VALID, phonenumbers.Leniency.POSSIBLE):
            for region in ("US", None):
                try:
                    for match in phonenumbers.PhoneNumberMatcher(
                        text, region, leniency=leniency
                    ):
                        num = match.number
                        digits = re.sub(r"\D", "", match.raw_string)
                        if len(digits) >= 7 and phonenumbers.is_possible_number(num):
                            fmt = (
                                phonenumbers.PhoneNumberFormat.NATIONAL
                                if num.country_code == 1
                                else phonenumbers.PhoneNumberFormat.INTERNATIONAL
                            )
                            return phonenumbers.format_number(num, fmt)
                except Exception:
                    continue
        return ""

    def _is_plausible_website(self, candidate: str, email: str) -> bool:
        low = candidate.lower()
        if (
            "@" in candidate
            or "linkedin.com" in low
            or "github.com" in low
            or email.lower() == low
        ):
            return False
        if low.startswith(("http://", "https://", "www.")):
            return True
        return bool(
            re.search(
                r"\.(?:com|dev|io|org|net|me|app|xyz|co|ai)(?:\.[a-z]{2})?$",
                low,
            )
        )

    def parse_personal_info(
        self, header_lines: List[str], full_text: str
    ) -> PersonalInfo:
        """Extract personal & contact information strictly from header and contact lines."""
        header_text = "\n".join(header_lines) if header_lines else full_text[:900]
        contact_scope = header_text if header_text.strip() else full_text[:900]

        email = ""
        email_match = self.EMAIL_RE.search(contact_scope) or self.EMAIL_RE.search(full_text)
        if email_match:
            email = email_match.group(0)

        phone = self._extract_phone(contact_scope) or self._extract_phone(full_text[:1000])

        linkedin = ""
        li_match = self.LINKEDIN_RE.search(full_text)
        if li_match:
            linkedin = f"linkedin.com/in/{li_match.group(1)}"

        github = ""
        gh_match = self.GITHUB_RE.search(full_text)
        if gh_match:
            github = f"github.com/{gh_match.group(1)}"

        # Check explicit labeled fields in header segments (Location:, Portfolio:, Website:)
        location = ""
        website = ""
        header_segments = [
            seg.strip()
            for line in header_lines
            for seg in re.split(r"[|•·]", line)
            if seg.strip()
        ]
        for seg in header_segments:
            loc_label = re.match(r"^(?:location|address)\s*:\s*(.+)$", seg, re.IGNORECASE)
            if loc_label and not location:
                location = loc_label.group(1).strip(" ,-|•·")
                continue

            web_label = re.match(
                r"^(?:portfolio|website|web|site|url)\s*:\s*(.+)$",
                seg,
                re.IGNORECASE,
            )
            if web_label and not website:
                val = web_label.group(1).strip(" ,-|•·")
                if val and "linkedin.com" not in val.lower() and "github.com" not in val.lower():
                    website = val
                    continue

        if not website:
            url_scope = self.EMAIL_RE.sub(" ", contact_scope)
            for url_match in self.URL_RE.finditer(url_scope):
                candidate = url_match.group(0).rstrip(".,;")
                if self._is_plausible_website(candidate, email):
                    website = candidate
                    break

        if not location:
            for seg in header_segments:
                if re.match(r"^(?:phone|tel|email|mail|github|linkedin|portfolio|website)\s*:", seg, re.IGNORECASE):
                    continue
                cleaned = self.EMAIL_RE.sub("", seg)
                cleaned = self.LINKEDIN_RE.sub("", cleaned)
                cleaned = self.GITHUB_RE.sub("", cleaned)
                cleaned = re.sub(r"\+?\(?\d[\d\s\-().]{6,}\d", "", cleaned)
                cleaned = cleaned.strip(" ,-|•·")
                if not cleaned:
                    continue
                if cleaned.lower() == "remote":
                    location = "Remote"
                    break
                loc_match = self.LOCATION_RE.search(cleaned)
                if loc_match:
                    location = loc_match.group(1).strip()
                    break

        name = ""
        name_line_idx = -1
        for idx, line in enumerate(header_lines[:8]):
            low = line.lower()
            if any(
                marker in low
                for marker in (
                    "resume",
                    "curriculum vitae",
                    "email:",
                    "phone:",
                    "location:",
                    "portfolio:",
                    "http",
                    "linkedin",
                    "github",
                )
            ):
                continue
            if "@" in line or any(ch.isdigit() for ch in line):
                continue
            candidate_part = re.split(r"[|•·]", line)[0].strip()
            words = candidate_part.split()
            if 2 <= len(words) <= 5 and all(
                re.match(r"^[A-Za-z][A-Za-z.\-']*$", w) for w in words
            ):
                name = candidate_part
                name_line_idx = idx
                break

        headline = ""
        if name_line_idx >= 0:
            first_line = header_lines[name_line_idx]
            if "|" in first_line:
                after_pipe = first_line.split("|", 1)[1].strip()
                if (
                    after_pipe
                    and ":" not in after_pipe
                    and "@" not in after_pipe
                    and not self._extract_phone(after_pipe)
                    and not DATE_RANGE_RE.search(after_pipe)
                    and after_pipe != location
                    and len(after_pipe.split()) <= 8
                ):
                    headline = after_pipe
            elif name_line_idx + 1 < len(header_lines):
                next_line = header_lines[name_line_idx + 1].strip()
                first_seg = re.split(r"[|•·]", next_line)[0].strip()
                if (
                    first_seg
                    and not re.match(
                        r"^(?:location|address|phone|tel|email|linkedin|github|portfolio|website)\s*:",
                        first_seg,
                        re.IGNORECASE,
                    )
                    and "@" not in first_seg
                    and not self._extract_phone(first_seg)
                    and not self.LINKEDIN_RE.search(first_seg)
                    and not self.GITHUB_RE.search(first_seg)
                    and not DATE_RANGE_RE.search(first_seg)
                    and not first_seg.endswith(".")
                    and first_seg != location
                    and first_seg != website
                    and 2 <= len(first_seg.split()) <= 8
                ):
                    headline = first_seg

        return PersonalInfo(
            name=name,
            headline=headline,
            email=email,
            phone=phone,
            location=location,
            linkedin=linkedin,
            github=github,
            website=website,
        )

    def _looks_like_role(self, text: str) -> bool:
        low = text.lower()
        return any(re.search(rf"\b{re.escape(kw)}\b", low) for kw in ROLE_KEYWORDS)

    def _looks_like_company(self, text: str) -> bool:
        low = text.lower()
        return any(re.search(rf"\b{re.escape(kw)}\b", low) for kw in COMPANY_KEYWORDS)

    def _split_company_and_location(self, segment: str) -> Tuple[str, str]:
        """Separate 'Company Name, City (Work Mode)' cleanly without discarding company."""
        # Find last comma outside parentheses
        depth = 0
        last_comma = -1
        for idx, ch in enumerate(segment):
            if ch in "([":
                depth += 1
            elif ch in ")]":
                depth = max(0, depth - 1)
            elif depth == 0 and ch == ",":
                last_comma = idx

        if last_comma <= 0:
            return segment.strip(), ""

        left = segment[:last_comma].strip()
        right = segment[last_comma + 1 :].strip()
        # Avoid splitting 'Acme, Inc.' or 'Acme, LLC' into company + location
        if re.match(r"^(?:inc|llc|ltd|corp|co|lp|llp)\.?$", right, re.IGNORECASE):
            return segment.strip(), ""
        if left and right:
            return left, right
        return segment.strip(), ""

    def _split_job_header_segments(
        self, segments: List[str]
    ) -> Tuple[str, str, str, str]:
        """Extract (position, company, location, duration) from delimited header segments."""
        position = ""
        company = ""
        location = ""
        duration = ""
        remaining: List[str] = []

        for seg in segments:
            seg = seg.strip()
            if not seg:
                continue
            if not duration and (DATE_RANGE_RE.fullmatch(seg) or SINGLE_YEAR_RE.fullmatch(seg)):
                duration = seg
            elif not location and (
                seg.lower() in ("remote", "hybrid", "on-site", "onsite")
                or (
                    not self._looks_like_company(seg)
                    and not self._looks_like_role(seg)
                    and re.fullmatch(r"[A-Z][A-Za-z.\- ]+,\s*[A-Z]{2}", seg)
                )
            ):
                location = seg
            else:
                remaining.append(seg)

        if len(remaining) == 1:
            part = remaining[0]
            at_match = re.match(r"^(.+?)\s+at\s+(.+)$", part, re.IGNORECASE)
            if at_match:
                position = at_match.group(1).strip()
                company, loc = self._split_company_and_location(at_match.group(2).strip())
                if loc and not location:
                    location = loc
            elif self._looks_like_role(part) and not self._looks_like_company(part):
                position = part
            else:
                company, loc = self._split_company_and_location(part)
                if loc and not location:
                    location = loc
        elif len(remaining) >= 2:
            first, second = remaining[0], remaining[1]
            if self._looks_like_company(first) and not self._looks_like_company(second):
                raw_company, position = first, second
            elif self._looks_like_role(second) and not self._looks_like_role(first):
                raw_company, position = first, second
            else:
                position, raw_company = first, second

            company, loc = self._split_company_and_location(raw_company)
            if loc and not location:
                location = loc
            if len(remaining) > 2 and not location:
                location = remaining[2]

        return position, company, location, duration

    def parse_experience(self, lines: List[str]) -> List[ExperienceEntry]:
        """Parse work experience entries and multi-line wrapped bullets."""
        entries: List[ExperienceEntry] = []
        current: Optional[ExperienceEntry] = None
        last_was_bullet = False

        def flush_current() -> None:
            nonlocal current, last_was_bullet
            if current and (current.position or current.company or current.bullets):
                current.id = f"exp-{len(entries) + 1}"
                entries.append(current)
            current = None
            last_was_bullet = False

        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue

            # 1. Bullet item (supports ASCII and Unicode bullets)
            if _is_bullet(stripped):
                bullet_text = _strip_bullet(stripped)
                if current is None:
                    current = ExperienceEntry()
                if bullet_text:
                    current.bullets.append(bullet_text)
                    last_was_bullet = True
                continue

            # 2. Pure date range line (must run BEFORE splitting on em-dash!)
            full_date_match = DATE_RANGE_RE.fullmatch(stripped)
            if full_date_match:
                if current and not current.duration:
                    current.duration = stripped
                    last_was_bullet = False
                    continue

            # 3. "Position at Company (Duration)"
            at_match = re.match(
                r"^(.+?)\s+at\s+(.+?)(?:\s*\(([^)]+)\))?$", stripped, re.IGNORECASE
            )
            if at_match and not last_was_bullet:
                flush_current()
                comp, loc = self._split_company_and_location(at_match.group(2).strip())
                current = ExperienceEntry(
                    position=at_match.group(1).strip(),
                    company=comp,
                    location=loc,
                    duration=(at_match.group(3) or "").strip(),
                )
                continue

            # 4. Delimited header line (|, •, — outside parentheses)
            if any(sep in stripped for sep in ("|", "•", "—", " – ")):
                parts = _split_pipe_outside_parens(stripped)
                if len(parts) >= 2:
                    pos, comp, loc, dur = self._split_job_header_segments(parts)
                    if (
                        current
                        and not current.bullets
                        and current.position
                        and not current.company
                        and comp
                        and not pos
                    ):
                        current.company = comp
                        if loc and not current.location:
                            current.location = loc
                        if dur and not current.duration:
                            current.duration = dur
                        last_was_bullet = False
                        continue

                    flush_current()
                    current = ExperienceEntry(
                        position=pos,
                        company=comp,
                        location=loc,
                        duration=dur,
                    )
                    continue

            # 5. Line containing a date range + text (e.g. "Senior Engineer  Jan 2021 - Present")
            date_match = DATE_RANGE_RE.search(stripped)
            if date_match:
                dur = date_match.group(0).strip()
                before_date = stripped[: date_match.start()].strip(" ,-|•()")
                if current and not current.duration and not before_date:
                    current.duration = dur
                    last_was_bullet = False
                    continue
                if current and not current.duration and not current.bullets and before_date:
                    comp, loc = self._split_company_and_location(before_date)
                    if not current.company and comp:
                        current.company = comp
                        if loc and not current.location:
                            current.location = loc
                    elif not current.position and before_date:
                        current.position = before_date
                    current.duration = dur
                    last_was_bullet = False
                    continue

                flush_current()
                pos, comp, loc, _ = self._split_job_header_segments([before_date])
                current = ExperienceEntry(
                    position=pos,
                    company=comp,
                    location=loc,
                    duration=dur,
                )
                continue

            # 6. Wrapped continuation of the previous bullet
            if last_was_bullet and current and current.bullets:
                current.bullets[-1] = f"{current.bullets[-1]} {stripped}".strip()
                continue

            # 7. Companion second header line (before bullets start)
            if current and not current.bullets:
                comp, loc = self._split_company_and_location(stripped)
                if not current.company and comp:
                    current.company = comp
                    if loc and not current.location:
                        current.location = loc
                    continue
                if not current.position and stripped:
                    current.position = stripped
                    continue

            # 8. Start a new entry
            flush_current()
            pos, comp, loc, dur = self._split_job_header_segments([stripped])
            current = ExperienceEntry(
                position=pos,
                company=comp,
                location=loc,
                duration=dur,
            )

        flush_current()
        return entries

    def _split_degree_and_field(self, degree_text: str) -> Tuple[str, str]:
        match = re.match(r"^(.+?)\s+in\s+(.+)$", degree_text, re.IGNORECASE)
        if match:
            return match.group(1).strip(), match.group(2).strip()
        return degree_text.strip(), ""

    def parse_education(self, lines: List[str]) -> List[EducationEntry]:
        """Parse education entries including bulleted degrees, GPA, and highlights."""
        entries: List[EducationEntry] = []
        current: Optional[EducationEntry] = None

        def flush_current() -> None:
            nonlocal current
            if current and (current.institution or current.degree or current.highlights):
                current.id = f"edu-{len(entries) + 1}"
                entries.append(current)
            current = None

        for raw_line in lines:
            stripped = _strip_bullet(raw_line).rstrip()
            if not stripped:
                continue
            if stripped.endswith(")."):
                stripped = stripped[:-1]
            elif stripped.endswith(".") and not re.search(r"(?:B\.Sc|M\.Sc|B\.S|M\.S|B\.A|M\.A|Ph\.D)\.$", stripped, re.IGNORECASE):
                stripped = stripped[:-1].strip()

            low = stripped.lower()

            gpa_match = re.search(
                r"\bGPA\s*[:\-]?\s*(\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?)",
                stripped,
                re.IGNORECASE,
            )
            if gpa_match and current and "|" not in stripped:
                current.gpa = gpa_match.group(1).replace(" ", "")
                if not re.fullmatch(r"GPA\s*[:\-]?\s*[\d./\s]+", stripped, re.IGNORECASE):
                    current.highlights.append(stripped)
                continue

            if low.startswith(("relevant coursework", "coursework", "honors", "activities", "thesis")):
                if current is None:
                    current = EducationEntry()
                current.highlights.append(stripped)
                continue

            # Extract trailing parenthesized duration like "(2022 — 2026)" BEFORE splitting on —
            extracted_duration = ""
            paren_date = re.search(r"\s*\(([^)]*(?:19|20)\d{2}[^)]*)\)\s*$", stripped)
            work_line = stripped
            if paren_date:
                candidate_dur = paren_date.group(1).strip()
                if DATE_RANGE_RE.search(candidate_dur) or SINGLE_YEAR_RE.search(candidate_dur):
                    extracted_duration = candidate_dur
                    work_line = stripped[: paren_date.start()].strip()

            if any(sep in work_line for sep in ("|", "•", "—")):
                parts = _split_pipe_outside_parens(work_line)
                if len(parts) >= 2:
                    has_new_degree = any(
                        any(dk in p.lower() for dk in DEGREE_KEYWORDS) for p in parts
                    )
                    has_new_inst = any(
                        any(ik in p.lower() for ik in INSTITUTION_KEYWORDS) for p in parts
                    )
                    if current and (
                        (has_new_degree and current.degree)
                        or (has_new_inst and current.institution)
                    ):
                        flush_current()
                    if current is None:
                        current = EducationEntry()

                    if extracted_duration and not current.duration:
                        current.duration = extracted_duration

                    for part in parts:
                        p_low = part.lower()
                        gpa_inline = re.search(
                            r"\bGPA\s*[:\-]?\s*(\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?)",
                            part,
                            re.IGNORECASE,
                        )
                        if gpa_inline:
                            current.gpa = gpa_inline.group(1).replace(" ", "")
                        elif DATE_RANGE_RE.fullmatch(part) or SINGLE_YEAR_RE.fullmatch(part):
                            current.duration = part
                        elif any(dk in p_low for dk in DEGREE_KEYWORDS) and not current.degree:
                            deg, fld = self._split_degree_and_field(part)
                            current.degree = deg
                            if fld and not current.field:
                                current.field = fld
                        elif any(ik in p_low for ik in INSTITUTION_KEYWORDS) and not current.institution:
                            current.institution = part
                        elif not current.institution:
                            current.institution = part
                        elif not current.degree:
                            deg, fld = self._split_degree_and_field(part)
                            current.degree = deg
                            if fld and not current.field:
                                current.field = fld
                    continue

            has_degree = any(dk in low for dk in DEGREE_KEYWORDS)
            has_inst = any(ik in low for ik in INSTITUTION_KEYWORDS)
            date_match = DATE_RANGE_RE.search(work_line) or SINGLE_YEAR_RE.search(work_line)

            if has_degree:
                if current and current.degree:
                    flush_current()
                if current is None:
                    current = EducationEntry()
                if extracted_duration and not current.duration:
                    current.duration = extracted_duration
                clean = work_line
                if date_match and not current.duration:
                    current.duration = date_match.group(0).strip()
                    clean = (
                        work_line[: date_match.start()] + work_line[date_match.end() :]
                    ).strip(" ,-|()")
                deg, fld = self._split_degree_and_field(clean)
                current.degree = deg
                if fld:
                    current.field = fld
                continue

            if has_inst:
                if current and current.institution:
                    flush_current()
                if current is None:
                    current = EducationEntry()
                if extracted_duration and not current.duration:
                    current.duration = extracted_duration
                clean = work_line
                if date_match and not current.duration:
                    current.duration = date_match.group(0).strip()
                    clean = (
                        work_line[: date_match.start()] + work_line[date_match.end() :]
                    ).strip(" ,-|()")
                current.institution = clean
                continue

            if current and (extracted_duration or date_match) and not current.duration:
                current.duration = extracted_duration or date_match.group(0).strip()

        flush_current()
        return entries

    def parse_projects(self, lines: List[str]) -> List[ProjectEntry]:
        """Parse project entries with subtitles, URLs, technologies, duration, and wrapped bullets."""
        entries: List[ProjectEntry] = []
        current: Optional[ProjectEntry] = None
        last_was_bullet = False

        def flush_current() -> None:
            nonlocal current, last_was_bullet
            if current and (current.name or current.bullets):
                current.id = f"proj-{len(entries) + 1}"
                entries.append(current)
            current = None
            last_was_bullet = False

        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue

            if _is_bullet(stripped):
                bullet_text = _strip_bullet(stripped)
                if current is None:
                    current = ProjectEntry()
                if not bullet_text:
                    continue

                # Check for labeled URL bullet like "Github URL: https://github.com/..."
                url_bullet = re.match(
                    r"^(?:github(?:\s+url)?|repo(?:sitory)?|live(?:\s+url)?|url|demo|link)\s*:\s*(https?://\S+|\S+\.\S+)$",
                    bullet_text,
                    re.IGNORECASE,
                )
                if url_bullet:
                    if not current.url:
                        current.url = url_bullet.group(1).rstrip(".,;")
                    last_was_bullet = False
                    continue

                current.bullets.append(bullet_text)
                last_was_bullet = True
                continue

            tech_line = re.match(
                r"^(?:tech\s*stack|technologies|tools|stack)\s*:\s*(.+)$",
                stripped,
                re.IGNORECASE,
            )
            if tech_line and current:
                techs = _split_outside_parens(tech_line.group(1))
                current.technologies.extend(techs)
                last_was_bullet = False
                continue

            url_only_match = self.URL_RE.fullmatch(stripped)
            if url_only_match and current and not current.url:
                current.url = stripped
                last_was_bullet = False
                continue

            looks_like_project_header = (
                any(sep in stripped for sep in ("|", "—"))
                or (
                    bool(current and current.bullets and current.bullets[-1].endswith("."))
                    and len(stripped.split()) <= 8
                    and not stripped.endswith(".")
                    and stripped[0].isupper()
                )
            )
            if (
                last_was_bullet
                and current
                and current.bullets
                and not looks_like_project_header
            ):
                current.bullets[-1] = f"{current.bullets[-1]} {stripped}".strip()
                continue

            # New project header
            flush_current()
            current = ProjectEntry()
            parts = _split_pipe_outside_parens(stripped)
            name_part = parts[0] if parts else stripped

            url_in_header = self.URL_RE.search(stripped)
            if url_in_header:
                candidate_url = url_in_header.group(0).rstrip(".,;)")
                if candidate_url.lower().startswith(("http://", "https://", "www.")) or "github.com" in candidate_url.lower():
                    current.url = candidate_url

            paren_match = re.match(r"^(.+?)\s*\(([^)]+)\)$", name_part)
            if paren_match:
                current.name = paren_match.group(1).strip()
                inner = paren_match.group(2).strip()
                if DATE_RANGE_RE.fullmatch(inner) or SINGLE_YEAR_RE.fullmatch(inner):
                    current.duration = inner
                else:
                    current.technologies.extend(_split_outside_parens(inner, ",;"))
            else:
                current.name = name_part

            for extra in parts[1:]:
                if current.url and extra == current.url:
                    continue
                if extra.lower().startswith(("http://", "https://", "www.")) or "github.com" in extra.lower():
                    current.url = extra
                elif DATE_RANGE_RE.search(extra) or SINGLE_YEAR_RE.fullmatch(extra):
                    current.duration = extra
                elif "," in extra or ";" in extra:
                    current.technologies.extend(_split_outside_parens(extra, ",;"))
                elif len(extra.split()) >= 2 and not current.role:
                    # Descriptive subtitle (e.g. "Multi-Tenant Cross-Account AWS Cost Auditor")
                    current.role = extra
                else:
                    current.technologies.append(extra)

        flush_current()
        return entries

    def parse_skills(self, lines: List[str]) -> List[str]:
        """Extract deduplicated skills preserving original casing and parenthesized details."""
        skills: List[str] = []
        seen: set[str] = set()

        for line in lines:
            cleaned = _strip_bullet(line)
            if not cleaned:
                continue
            cleaned = SKILL_CATEGORY_PREFIX_RE.sub("", cleaned).strip()
            if not cleaned:
                continue
            for token in _split_outside_parens(cleaned):
                skill = token.strip().strip("•-*")
                if not skill or len(skill) > 80:
                    continue
                key = skill.lower()
                if key not in seen:
                    seen.add(key)
                    skills.append(skill)
        return skills

    def parse_certifications(self, lines: List[str]) -> List[CertificationEntry]:
        """Parse bulleted certification entries with optional wrapped continuation lines."""
        items: List[str] = []
        for raw_line in lines:
            stripped = raw_line.strip()
            if not stripped:
                continue
            if _is_bullet(stripped) or not items:
                items.append(_strip_bullet(stripped))
            else:
                items[-1] = f"{items[-1]} {stripped}".strip()

        certs: List[CertificationEntry] = []
        for cleaned in items:
            if not cleaned:
                continue
            # Extract inline verification / credential URL if present
            url = ""
            work = cleaned
            url_match = re.search(
                r"(?:(?:url|link|credential|verify)\s*:\s*)?(https?://\S+|www\.\S+)",
                work,
                re.IGNORECASE,
            )
            if url_match:
                url = url_match.group(1).rstrip(".,;)")
                work = (
                    work[: url_match.start()] + " " + work[url_match.end() :]
                ).strip(" |—-•·")

            # Extract trailing parenthesized year/range cleanly
            date = ""
            paren_year = re.search(r"\s*\(((?:19|20)\d{2}(?:\s*[-–—]\s*(?:19|20)\d{2})?)\)\s*$", work)
            if paren_year:
                date = paren_year.group(1).strip()
                work = work[: paren_year.start()].strip()

            parts = _split_pipe_outside_parens(work)
            name = parts[0] if parts else work
            issuer = ""
            for extra in parts[1:]:
                if (DATE_RANGE_RE.fullmatch(extra) or SINGLE_YEAR_RE.fullmatch(extra)) and not date:
                    date = extra
                elif not issuer:
                    issuer = extra
                else:
                    issuer = f"{issuer}, {extra}"
            certs.append(CertificationEntry(name=name, issuer=issuer, date=date, url=url))
        return certs

    def parse_languages(self, lines: List[str]) -> List[str]:
        """Extract spoken/written languages preserving proficiency labels."""
        languages: List[str] = []
        seen: set[str] = set()
        for line in lines:
            cleaned = _strip_bullet(line).rstrip(".")
            if not cleaned:
                continue
            for item in _split_outside_parens(cleaned, ",;|•"):
                lang = item.strip().rstrip(".")
                if not lang:
                    continue
                key = lang.lower()
                if key not in seen:
                    seen.add(key)
                    languages.append(lang)
        return languages

    def calculate_profile_confidence(self, profile: CandidateProfile) -> float:
        """Compute deterministic 0-100 completeness score for extracted profile."""
        score = 0.0
        if profile.personal.name.strip():
            score += 15.0
        if profile.personal.email.strip() or profile.personal.phone.strip():
            score += 15.0
        if profile.experience:
            score += 25.0
        if profile.education:
            score += 15.0
        if profile.skills:
            score += 15.0
        if profile.summary.strip() or profile.projects:
            score += 15.0
        return min(score, 100.0)

    def parse_text(
        self,
        text: str,
        source_format: str = "txt",
        initial_warnings: Optional[List[str]] = None,
    ) -> ParseResumeResponse:
        """Parse extracted resume text into a strictly grounded CandidateProfile."""
        warnings = list(initial_warnings or [])
        normalized = _normalize_text(text).strip()

        if not normalized:
            empty_profile = CandidateProfile()
            return ParseResumeResponse(
                profile=empty_profile,
                raw_text="",
                source_format=source_format,
                detected_sections=[],
                confidence_score=0.0,
                warnings=warnings,
            )

        header_lines, canonical_sections, custom_raw, detected_order = (
            self.segment_sections(normalized)
        )

        personal = self.parse_personal_info(header_lines, normalized)
        summary = " ".join(canonical_sections.get("summary", [])).strip()
        experience = self.parse_experience(canonical_sections.get("experience", []))
        education = self.parse_education(canonical_sections.get("education", []))
        projects = self.parse_projects(canonical_sections.get("projects", []))
        skills = self.parse_skills(canonical_sections.get("skills", []))
        certifications = self.parse_certifications(
            canonical_sections.get("certifications", [])
        )
        languages = self.parse_languages(canonical_sections.get("languages", []))

        custom_sections: List[CustomSection] = []
        for idx, (key, (title, items)) in enumerate(custom_raw.items(), start=1):
            clean_items = [_strip_bullet(item) for item in items if item.strip()]
            custom_sections.append(
                CustomSection(
                    id=f"custom-{idx}",
                    title=title,
                    items=clean_items,
                    raw_text="\n".join(items),
                )
            )

        profile = CandidateProfile(
            personal=personal,
            summary=summary,
            experience=experience,
            education=education,
            projects=projects,
            skills=skills,
            certifications=certifications,
            languages=languages,
            custom_sections=custom_sections,
        )

        confidence = self.calculate_profile_confidence(profile)
        return ParseResumeResponse(
            profile=profile,
            raw_text=normalized,
            source_format=source_format,
            detected_sections=detected_order,
            confidence_score=confidence,
            warnings=warnings,
        )

    def parse_bytes(self, content: bytes, filename: str) -> ParseResumeResponse:
        """Parse uploaded PDF, DOCX, or TXT bytes directly in memory."""
        raw_text, source_format, warnings = self.extract_text_from_bytes(
            content, filename
        )
        return self.parse_text(
            raw_text, source_format=source_format, initial_warnings=warnings
        )

    def to_legacy_resume_info(self, parsed: ParseResumeResponse) -> ResumeInfo:
        """Convert CandidateProfile response to legacy ResumeInfo for /extract_resume."""
        p = parsed.profile
        work_exp = [
            WorkExperience(
                company=exp.company,
                position=exp.position,
                duration=exp.duration,
                location=exp.location,
                responsibilities=list(exp.bullets),
            )
            for exp in p.experience
        ]
        edu_list = [
            Education(
                institution=edu.institution,
                degree=edu.degree,
                field=edu.field,
                year=edu.duration,
                gpa=edu.gpa,
            )
            for edu in p.education
        ]
        sections: List[ResumeSection] = []
        if p.summary:
            sections.append(
                ResumeSection(
                    section_name="summary", content=[p.summary], raw_text=p.summary
                )
            )
        if work_exp:
            sections.append(
                ResumeSection(
                    section_name="experience",
                    content=[b for e in work_exp for b in e.responsibilities],
                    raw_text="\n".join(b for e in work_exp for b in e.responsibilities),
                )
            )
        if edu_list:
            sections.append(
                ResumeSection(
                    section_name="education",
                    content=[f"{e.degree} - {e.institution}".strip(" -") for e in edu_list],
                    raw_text="\n".join(
                        f"{e.degree} - {e.institution}".strip(" -") for e in edu_list
                    ),
                )
            )
        if p.skills:
            sections.append(
                ResumeSection(
                    section_name="skills",
                    content=list(p.skills),
                    raw_text=", ".join(p.skills),
                )
            )

        return ResumeInfo(
            name=p.personal.name,
            contact_info=ContactInfo(
                email=p.personal.email,
                phone=p.personal.phone,
                address=p.personal.location,
                linkedin=p.personal.linkedin,
                github=p.personal.github,
            ),
            work_experience=work_exp,
            education=edu_list,
            skills=list(p.skills),
            languages=list(p.languages),
            certifications=[c.name for c in p.certifications],
            sections=sections,
            summary=p.summary,
        )

    def parse_resume(self, file_path: str) -> ResumeInfo:
        """Legacy path-based compatibility method."""
        path = Path(file_path)
        parsed = self.parse_bytes(path.read_bytes(), path.name)
        return self.to_legacy_resume_info(parsed)
