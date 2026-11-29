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


class ParseResumeResponse(BaseModel):
    profile: CandidateProfile
    raw_text: str
    source_format: str
    detected_sections: List[str] = Field(default_factory=list)
    confidence_score: float = 0.0
    warnings: List[str] = Field(default_factory=list)
