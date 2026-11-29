from pydantic import BaseModel
from typing import List, Optional, Dict, Any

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
    responsibilities: List[str] = []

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
    skills: List[str] = []
    languages: List[str] = []
    certifications: List[str] = []
    sections: List[ResumeSection] = []
    summary: Optional[str] = ""

class JobDescriptionAnalysis(BaseModel):
    skills: List[str]
    qualifications: List[str] = []

class ResumeAnalysisResult(BaseModel):
    extracted_info: ResumeInfo
    confidence_score: float
    processing_errors: List[str] = []