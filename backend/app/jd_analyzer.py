import re
from typing import Dict, List, Optional, Tuple

from models import JDAnalysisResponse

# Canonical skill -> accepted aliases (matched deterministically with boundary guards).
SKILL_ALIASES: Dict[str, List[str]] = {
    # Languages
    "Python": ["python", "python3"],
    "TypeScript": ["typescript", "ts"],
    "JavaScript": ["javascript", "js", "ecmascript", "es6"],
    "Java": ["java"],
    "C++": ["c++", "cpp"],
    "C#": ["c#", "csharp"],
    "C": ["c language"],
    "Go": ["golang"],
    "Rust": ["rust"],
    "Ruby": ["ruby"],
    "PHP": ["php"],
    "Swift": ["swift"],
    "Kotlin": ["kotlin"],
    "Scala": ["scala"],
    "SQL": ["sql"],
    "Bash": ["bash", "shell scripting"],
    "PowerShell": ["powershell"],
    "HTML": ["html", "html5"],
    "CSS": ["css", "css3"],
    # Frontend
    "React": ["react", "react.js", "reactjs"],
    "Next.js": ["next.js", "nextjs"],
    "Vue.js": ["vue", "vue.js", "vuejs"],
    "Angular": ["angular", "angularjs"],
    "Svelte": ["svelte", "sveltekit"],
    "Tailwind CSS": ["tailwind", "tailwind css", "tailwindcss"],
    "Redux": ["redux"],
    "Sass": ["sass", "scss"],
    "Webpack": ["webpack"],
    "Vite": ["vite"],
    "Playwright": ["playwright"],
    "Cypress": ["cypress"],
    "Jest": ["jest"],
    "Vitest": ["vitest"],
    # Backend & APIs
    "Node.js": ["node.js", "nodejs", "node"],
    "Express": ["express", "express.js", "expressjs"],
    "NestJS": ["nestjs", "nest.js"],
    "FastAPI": ["fastapi"],
    "Django": ["django"],
    "Flask": ["flask"],
    "Spring Boot": ["spring boot", "spring"],
    ".NET": [".net", "dotnet", "asp.net"],
    "Ruby on Rails": ["ruby on rails", "rails"],
    "Laravel": ["laravel"],
    "REST APIs": ["rest api", "rest apis", "restful", "rest"],
    "GraphQL": ["graphql"],
    "gRPC": ["grpc"],
    "Microservices": ["microservices", "microservice"],
    "WebSockets": ["websockets", "websocket"],
    "Celery": ["celery"],
    "Pydantic": ["pydantic"],
    # Databases & Messaging
    "PostgreSQL": ["postgresql", "postgres"],
    "MySQL": ["mysql"],
    "SQLite": ["sqlite"],
    "MongoDB": ["mongodb", "mongo"],
    "Redis": ["redis"],
    "Elasticsearch": ["elasticsearch", "elastic search"],
    "DynamoDB": ["dynamodb"],
    "Cassandra": ["cassandra"],
    "Oracle": ["oracle db", "oracle"],
    "Supabase": ["supabase"],
    "Prisma": ["prisma"],
    "SQLAlchemy": ["sqlalchemy"],
    "Kafka": ["kafka", "apache kafka"],
    "RabbitMQ": ["rabbitmq"],
    # Cloud & DevOps
    "AWS": ["aws", "amazon web services"],
    "GCP": ["gcp", "google cloud", "google cloud platform"],
    "Azure": ["azure", "microsoft azure"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "Terraform": ["terraform"],
    "Ansible": ["ansible"],
    "Helm": ["helm"],
    "CI/CD": ["ci/cd", "cicd", "continuous integration", "continuous deployment"],
    "GitHub Actions": ["github actions"],
    "Jenkins": ["jenkins"],
    "GitLab CI": ["gitlab ci", "gitlab"],
    "Git": ["git"],
    "Linux": ["linux"],
    "Nginx": ["nginx"],
    "Prometheus": ["prometheus"],
    "Grafana": ["grafana"],
    "Datadog": ["datadog"],
    "Serverless": ["serverless", "aws lambda", "lambda"],
    # Data & AI/ML
    "Machine Learning": ["machine learning", "ml"],
    "Deep Learning": ["deep learning"],
    "NLP": ["nlp", "natural language processing"],
    "PyTorch": ["pytorch"],
    "TensorFlow": ["tensorflow"],
    "Scikit-learn": ["scikit-learn", "sklearn"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "Apache Spark": ["spark", "apache spark", "pyspark"],
    "Airflow": ["airflow", "apache airflow"],
    "dbt": ["dbt"],
    "Snowflake": ["snowflake"],
    "BigQuery": ["bigquery"],
    "LangChain": ["langchain"],
    "LLM": ["llm", "llms", "large language models"],
    "RAG": ["rag", "retrieval augmented generation"],
    "Data Science": ["data science"],
    "ETL": ["etl"],
    "Tableau": ["tableau"],
    "Power BI": ["power bi"],
    # Testing, Mobile & Product/Design
    "Pytest": ["pytest"],
    "Unit Testing": ["unit testing", "unit tests"],
    "TDD": ["tdd", "test-driven development"],
    "OAuth": ["oauth", "oauth2", "oidc"],
    "JWT": ["jwt"],
    "React Native": ["react native"],
    "Flutter": ["flutter"],
    "iOS": ["ios"],
    "Android": ["android"],
    "Figma": ["figma"],
    "UI/UX": ["ui/ux", "ux design", "ui design"],
    "Agile": ["agile", "scrum"],
    "Jira": ["jira"],
    "System Design": ["system design"],
    "Distributed Systems": ["distributed systems"],
}

# Build reverse lookup for fast canonicalization
_ALIAS_TO_CANONICAL: Dict[str, str] = {}
_COMPILED_ALIAS_PATTERNS: List[Tuple[str, re.Pattern[str]]] = []

for _canonical, _aliases in SKILL_ALIASES.items():
    _ALIAS_TO_CANONICAL[_canonical.lower()] = _canonical
    for _alias in _aliases:
        _ALIAS_TO_CANONICAL[_alias.lower()] = _canonical
        # Skip short ambiguous 2-letter tokens in free text except handled carefully
        escaped = re.escape(_alias)
        pattern = re.compile(
            rf"(?<![A-Za-z0-9_+#.]){escaped}(?![A-Za-z0-9_+#]|\.[A-Za-z0-9])",
            re.IGNORECASE,
        )
        _COMPILED_ALIAS_PATTERNS.append((_canonical, pattern))

# Special strict patterns for short or ambiguous language names
_GO_CONTEXT_RE = re.compile(
    r"(?:(?<![A-Za-z0-9_])\bGo\b(?=\s*(?:[,/|&]|\band\b|\bor\b|programming|developer|engineer|backend|services|microservices|code))|"
    r"(?:(?:\band|\bor|\bin|\bwith|\busing|[,/|&])\s+\bGo\b(?=$|[\s.,;/|)]))|"
    r"\bgolang\b)",
)
_R_CONTEXT_RE = re.compile(
    r"(?:\bR\s+(?:programming|studio|shiny|packages?)\b|"
    r"(?:Python|SQL|SAS|Julia|Scala)\s*[,/|&]\s*\bR\b|"
    r"\bR\s*[,/|&]\s*(?:Python|SQL|SAS)\b)"
)

_AMBIGUOUS_LOWER_TOKENS = {"ts", "js", "ml", "node", "spring", "git", "spark", "rest", "lambda"}


def canonicalize_skill(token: str) -> str:
    """Map an explicit skill token (e.g. 'Postgres' or 'K8s') to its canonical name if known."""
    cleaned = token.strip()
    if not cleaned:
        return ""
    return _ALIAS_TO_CANONICAL.get(cleaned.lower(), cleaned)


def extract_canonical_skills(text: str) -> List[str]:
    """Extract canonical skills from free-form text with boundary and context guards."""
    if not text or not text.strip():
        return []

    found: List[str] = []
    seen: set[str] = set()

    def add(skill: str) -> None:
        if skill not in seen:
            seen.add(skill)
            found.append(skill)

    # Strict contextual checks for Go and R
    if _GO_CONTEXT_RE.search(text):
        add("Go")
    if _R_CONTEXT_RE.search(text):
        add("R")

    for canonical, pattern in _COMPILED_ALIAS_PATTERNS:
        if canonical in ("Go", "R"):
            continue
        # Guard short/ambiguous aliases (e.g., "ts", "js", "spring", "git") unless matched properly
        match = pattern.search(text)
        if not match:
            continue
        matched_lower = match.group(0).lower()
        if matched_lower == "ts" and "typescript" not in text.lower():
            # Require uppercase TS or comma-delimited tech list to avoid false positives
            if not re.search(r"(?:React|JavaScript|Python|Next\.js)\s*[,/|]\s*TS\b|\bTS\s*[,/|]\s*(?:React|JS)\b", text):
                continue
        if matched_lower == "js" and not re.search(r"\bJS\b", text):
            continue
        if matched_lower == "ml" and not re.search(r"\bML\b", text):
            continue
        if matched_lower == "rest" and not re.search(r"\bREST(?:ful)?(?:\s+APIs?)?\b", text):
            continue
        if matched_lower == "spring" and not re.search(r"\bSpring(?:\s+Boot)?\b", text):
            continue
        add(canonical)

    return found


_SECTION_HEADER_RE = {
    "required": re.compile(
        r"^(?:requirements?|required\s+(?:skills|qualifications)|must\s+have|"
        r"minimum\s+qualifications|what\s+you\s+bring|qualifications?)\s*:?$",
        re.IGNORECASE,
    ),
    "preferred": re.compile(
        r"^(?:preferred(?:\s+(?:skills|qualifications))?|nice\s+to\s+have|"
        r"bonus(?:\s+points|\s+skills)?|plus|desired(?:\s+skills)?)\s*:?$",
        re.IGNORECASE,
    ),
    "responsibilities": re.compile(
        r"^(?:responsibilities|key\s+responsibilities|what\s+you(?:'ll|\s+will)\s+do|"
        r"the\s+role|duties|about\s+the\s+role)\s*:?$",
        re.IGNORECASE,
    ),
}


_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_HIRING_EMAIL_PREFIXES = (
    "career",
    "careers",
    "job",
    "jobs",
    "hr",
    "hiring",
    "talent",
    "recruit",
    "recruitment",
    "people",
    "apply",
)


def _extract_contact_emails(text: str) -> List[str]:
    """Extract unique email addresses from JD, prioritizing hiring/careers addresses."""
    seen: set[str] = set()
    found: List[str] = []
    for match in _EMAIL_RE.finditer(text):
        email = match.group(0).rstrip(".,;)")
        low = email.lower()
        if low not in seen:
            seen.add(low)
            found.append(email)

    def sort_key(addr: str) -> tuple[int, int]:
        local = addr.split("@", 1)[0].lower()
        is_hiring = any(local == p or local.startswith(p) for p in _HIRING_EMAIL_PREFIXES)
        return (0 if is_hiring else 1, found.index(addr))

    return sorted(found, key=sort_key)


def _extract_company_name(lines: List[str]) -> str:
    """Extract company name conservatively only when explicitly labeled."""
    for line in lines[:12]:
        m = re.match(
            r"^(?:company|organization|employer|about)\s*:\s*(.+)$",
            line.strip(),
            re.IGNORECASE,
        )
        if m:
            val = m.group(1).strip()
            if val and len(val.split()) <= 8:
                return val
    return ""


def _extract_role_title(lines: List[str]) -> str:
    for line in lines[:5]:
        stripped = line.strip()
        if not stripped:
            continue
        prefix_match = re.match(
            r"^(?:job\s*title|role|position|title)\s*:\s*(.+)$",
            stripped,
            re.IGNORECASE,
        )
        if prefix_match:
            return prefix_match.group(1).strip()

    for line in lines[:4]:
        stripped = line.strip()
        if not stripped or stripped.endswith("."):
            continue
        if re.match(
            r"^(?:company|organization|employer|location|email|how\s+to\s+apply|we\s+are|about\s+us|our\s+team)\b",
            stripped,
            re.IGNORECASE,
        ):
            continue
        if 2 <= len(stripped.split()) <= 8 and not any(
            h.match(stripped) for h in _SECTION_HEADER_RE.values()
        ):
            return stripped
    return ""


def _extract_min_years(text: str) -> Optional[int]:
    matches = re.findall(
        r"\b(\d{1,2})\s*(?:\+|-\s*\d{1,2})?\s*years?\s+(?:of\s+)?(?:[A-Za-z]+\s+){0,3}experience\b",
        text,
        re.IGNORECASE,
    )
    if not matches:
        matches = re.findall(
            r"\bexperience\s+(?:of\s+)?(\d{1,2})\+?\s*years?\b",
            text,
            re.IGNORECASE,
        )
    if not matches:
        return None
    years = [int(m) for m in matches if int(m) <= 25]
    return max(years) if years else None


def _extract_education_requirement(text: str) -> str:
    low = text.lower()
    if re.search(r"\b(?:phd|ph\.d\.?|doctorate)\b", low):
        return "PhD / Doctorate"
    if re.search(r"\bmaster(?:'s)?(?:\s+degree)?\b|\bm\.s\.?\b", low):
        return "Master's degree"
    if re.search(r"\bbachelor(?:'s)?(?:\s+degree)?\b|\bb\.s\.?\b|\bbs/ba\b", low):
        return "Bachelor's degree"
    return ""


def analyze_job_description_local(job_description: str) -> JDAnalysisResponse:
    """Analyze a job description 100% locally with zero Gemini API calls."""
    text = (job_description or "").strip()
    if not text:
        return JDAnalysisResponse()

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    role_title = _extract_role_title(lines)

    sections: Dict[str, List[str]] = {
        "general": [],
        "required": [],
        "preferred": [],
        "responsibilities": [],
    }
    current = "general"

    for line in lines:
        matched_section = None
        for sec_name, pat in _SECTION_HEADER_RE.items():
            if pat.match(line):
                matched_section = sec_name
                break
        if matched_section:
            current = matched_section
            continue

        # Handle inline labels like "Nice to have: Kubernetes, Terraform"
        inline_pref = re.match(
            r"^(?:nice\s+to\s+have|preferred(?:\s+skills)?|bonus)\s*:\s*(.+)$",
            line,
            re.IGNORECASE,
        )
        if inline_pref:
            sections["preferred"].append(inline_pref.group(1).strip())
            continue

        inline_req = re.match(
            r"^(?:requirements?|required\s+skills|must\s+have)\s*:\s*(.+)$",
            line,
            re.IGNORECASE,
        )
        if inline_req:
            sections["required"].append(inline_req.group(1).strip())
            continue

        sections[current].append(line)

    preferred_text = "\n".join(sections["preferred"])
    preferred_skills_raw = extract_canonical_skills(preferred_text)

    required_text = "\n".join(sections["required"])
    general_and_resp_text = "\n".join(sections["general"] + sections["responsibilities"])

    if required_text.strip():
        required_skills = extract_canonical_skills(required_text)
        # Also catch must-have skills mentioned in the intro/role summary if not listed in preferred
        for skill in extract_canonical_skills(general_and_resp_text):
            if skill not in required_skills and skill not in preferred_skills_raw:
                required_skills.append(skill)
    else:
        required_skills = [
            s
            for s in extract_canonical_skills(general_and_resp_text)
            if s not in preferred_skills_raw
        ]

    preferred_skills = [s for s in preferred_skills_raw if s not in required_skills]

    # Responsibilities bullets
    responsibilities: List[str] = []
    for line in sections["responsibilities"]:
        clean = re.sub(r"^[•\-\*○◦▪–—]+\s*", "", line).strip()
        if len(clean) >= 8:
            responsibilities.append(clean)

    # Qualifications lines
    qualifications: List[str] = []
    for line in sections["required"] + sections["preferred"]:
        clean = re.sub(r"^[•\-\*○◦▪–—]+\s*", "", line).strip()
        if len(clean) >= 8 and clean not in qualifications:
            qualifications.append(clean)

    if not qualifications:
        for pat in (
            r"(\d+\+?\s*years?\s+(?:of\s+)?experience[^.\n]*)",
            r"(bachelor'?s?\s+degree[^.\n]*|master'?s?\s+degree[^.\n]*|phd[^.\n]*)",
            r"(experience\s+(?:with|in)\s+[^.\n]+)",
        ):
            for match in re.findall(pat, text, re.IGNORECASE):
                m_clean = match.strip()
                if m_clean and m_clean not in qualifications:
                    qualifications.append(m_clean)

    keywords: List[str] = []
    for s in required_skills + preferred_skills:
        if s not in keywords:
            keywords.append(s)

    return JDAnalysisResponse(
        role_title=role_title,
        company_name=_extract_company_name(lines),
        contact_emails=_extract_contact_emails(text),
        required_skills=required_skills,
        preferred_skills=preferred_skills,
        responsibilities=responsibilities[:10],
        qualifications=qualifications[:12],
        keywords=keywords,
        min_years_experience=_extract_min_years(text),
        education_requirement=_extract_education_requirement(text),
    )
