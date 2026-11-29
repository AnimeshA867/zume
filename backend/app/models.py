from pydantic import BaseModel, Field
from typing import List, Optional


class MsgPayload(BaseModel):
    msg_id: int
    msg_name: str


class ContactInfo(BaseModel):
    email: Optional[str] = ""
    phone: Optional[str] = ""
    address: Optional[str] = ""
    linkedin: Optional[str] = ""
    github: Optional[str] = ""


class WorkExperience(BaseModel):
    company: str
    position: str
    duration: str
    location: Optional[str] = ""
    responsibilities: List[str] = Field(default_factory=list)


class Education(BaseModel):
    institution: str
    degree: str
    field: Optional[str] = ""
    year: Optional[str] = ""
    gpa: Optional[str] = ""


class ResumeSection(BaseModel):
    section_name: str
    content: List[str]
    raw_text: str


class ResumeInfo(BaseModel):
    name: str
    contact_info: ContactInfo
    work_experience: List[WorkExperience]
    education: List[Education]
    skills: List[str] = Field(default_factory=list)
    languages: List[str] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    sections: List[ResumeSection] = Field(default_factory=list)
    summary: Optional[str] = ""


class JobDescriptionAnalysis(BaseModel):
    skills: List[str]
    qualifications: List[str] = Field(default_factory=list)


class ResumeAnalysisResult(BaseModel):
    extracted_info: ResumeInfo
    confidence_score: float
    processing_errors: List[str] = Field(default_factory=list)


# --- Phase 1 Canonical Candidate Profile Schemas ---


class PersonalInfo(BaseModel):
    name: str = ""
    headline: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    linkedin: str = ""
    github: str = ""
    website: str = ""


class ExperienceEntry(BaseModel):
    id: str = ""
    position: str = ""
    company: str = ""
    location: str = ""
    duration: str = ""
    bullets: List[str] = Field(default_factory=list)


class EducationEntry(BaseModel):
    id: str = ""
    institution: str = ""
    degree: str = ""
    field: str = ""
    duration: str = ""
    gpa: str = ""
    highlights: List[str] = Field(default_factory=list)


class ProjectEntry(BaseModel):
    id: str = ""
    name: str = ""
    role: str = ""
    duration: str = ""
    url: str = ""
    technologies: List[str] = Field(default_factory=list)
    bullets: List[str] = Field(default_factory=list)


class CertificationEntry(BaseModel):
    name: str = ""
    issuer: str = ""
    date: str = ""
    url: str = ""


class CustomSection(BaseModel):
    id: str = ""
    title: str = ""
    items: List[str] = Field(default_factory=list)
    raw_text: str = ""


class CandidateProfile(BaseModel):
    personal: PersonalInfo = Field(default_factory=PersonalInfo)
    summary: str = ""
    experience: List[ExperienceEntry] = Field(default_factory=list)
    education: List[EducationEntry] = Field(default_factory=list)
    projects: List[ProjectEntry] = Field(default_factory=list)
    skills: List[str] = Field(default_factory=list)
    certifications: List[CertificationEntry] = Field(default_factory=list)
    languages: List[str] = Field(default_factory=list)
    custom_sections: List[CustomSection] = Field(default_factory=list)


class ParseVerificationMeta(BaseModel):
    status: str = "skipped"  # verified | corrected | skipped | error
    is_accurate: bool = True
    issues_found: List[str] = Field(default_factory=list)
    model_used: str = ""
    cached: bool = False


class ParseResumeResponse(BaseModel):
    profile: CandidateProfile
    raw_text: str
    source_format: str
    detected_sections: List[str] = Field(default_factory=list)
    confidence_score: float = 0.0
    warnings: List[str] = Field(default_factory=list)
    ai_verification: Optional[ParseVerificationMeta] = None


class VerifyParseRequest(BaseModel):
    raw_text: str
    parsed_profile: CandidateProfile
    force_refresh: bool = False


class VerifyParseResponse(BaseModel):
    profile: CandidateProfile
    verification: ParseVerificationMeta


# --- Phase 2 JD Analysis, Match/Gap Engine & Tailoring Schemas ---


class AnalyzeJDRequest(BaseModel):
    job_description: str


class JDAnalysisResponse(BaseModel):
    role_title: str = ""
    company_name: str = ""
    contact_emails: List[str] = Field(default_factory=list)
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    responsibilities: List[str] = Field(default_factory=list)
    qualifications: List[str] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)
    min_years_experience: Optional[int] = None
    education_requirement: str = ""


class MatchProfileRequest(BaseModel):
    profile: CandidateProfile
    job_description: str


class SkillMatch(BaseModel):
    skill: str
    evidence_locations: List[str] = Field(default_factory=list)


class ATSCheck(BaseModel):
    id: str
    label: str
    passed: bool
    detail: str


class MatchGapReport(BaseModel):
    overall_score: float
    required_match_ratio: float
    matched_required_skills: List[SkillMatch] = Field(default_factory=list)
    missing_required_skills: List[str] = Field(default_factory=list)
    matched_preferred_skills: List[SkillMatch] = Field(default_factory=list)
    missing_preferred_skills: List[str] = Field(default_factory=list)
    estimated_years_experience: float = 0.0
    experience_alignment: str = "not_specified"
    education_alignment: str = "not_specified"
    ats_checks: List[ATSCheck] = Field(default_factory=list)
    summary: str = ""
    jd_analysis: JDAnalysisResponse


class TailorChange(BaseModel):
    section: str
    entry_id: str = ""
    reason: str
    before: str = ""
    after: str = ""


class VerificationReport(BaseModel):
    passed: bool
    blocked_additions: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class TailorResumeRequest(BaseModel):
    profile: CandidateProfile
    job_description: str
    focus_notes: str = ""
    force_refresh: bool = False


class TailorResumeResponse(BaseModel):
    tailored_profile: CandidateProfile
    changes: List[TailorChange] = Field(default_factory=list)
    before_match: MatchGapReport
    after_match: MatchGapReport
    verification: VerificationReport
    model_used: str
    cached: bool = False


# --- Phase 5 PostgreSQL Persistence Schemas ---


class SaveProfileRequest(BaseModel):
    label: str
    profile: CandidateProfile
    profile_id: Optional[str] = None


class SavedProfileSummary(BaseModel):
    id: str
    label: str
    candidate_name: str = ""
    headline: str = ""
    updated_at: str


class SavedProfileRecord(SavedProfileSummary):
    profile: CandidateProfile


class SaveApplicationRequest(BaseModel):
    role_title: str = ""
    company_hint: str = ""
    job_description: str
    base_profile: CandidateProfile
    tailor_response: TailorResumeResponse


class SavedApplicationSummary(BaseModel):
    id: str
    role_title: str = ""
    company_hint: str = ""
    before_score: float = 0.0
    after_score: float = 0.0
    model_used: str = ""
    created_at: str


class SavedApplicationRecord(SavedApplicationSummary):
    job_description: str
    base_profile: CandidateProfile
    tailor_response: TailorResumeResponse


# --- Phase 7 Resume Rating & Quality Scorecard Schemas ---


class RatingCategory(BaseModel):
    id: str
    label: str
    score: float
    max_score: float
    status: str  # strong | fair | weak
    detail: str


class AIRecruiterCritique(BaseModel):
    verdict: str
    top_strengths: List[str] = Field(default_factory=list)
    priority_fixes: List[str] = Field(default_factory=list)
    model_used: str = ""
    cached: bool = False


class RateResumeRequest(BaseModel):
    profile: CandidateProfile
    job_description: str = ""
    include_ai_critique: bool = False
    force_refresh: bool = False


class RateResumeResponse(BaseModel):
    overall_score: float
    grade: str
    summary: str
    categories: List[RatingCategory] = Field(default_factory=list)
    strengths: List[str] = Field(default_factory=list)
    improvements: List[str] = Field(default_factory=list)
    ai_critique: Optional[AIRecruiterCritique] = None
