from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from models import (
    MsgPayload,
    ResumeInfo,
    JobDescriptionAnalysis,
    ResumeAnalysisResult,
    WorkExperience,
    Education,
    ParseResumeResponse,
    AnalyzeJDRequest,
    JDAnalysisResponse,
    MatchProfileRequest,
    MatchGapReport,
    TailorResumeRequest,
    TailorResumeResponse,
    SaveProfileRequest,
    SavedProfileSummary,
    SavedProfileRecord,
    SaveApplicationRequest,
    SavedApplicationSummary,
    SavedApplicationRecord,
    VerifyParseRequest,
    VerifyParseResponse,
    RateResumeRequest,
    RateResumeResponse,
)
from resume_parser import ResumeParser
from jd_analyzer import analyze_job_description_local
from match_engine import match_profile_to_jd
from gemini_tailor import (
    ConfigurationError,
    GeminiTailorService,
    RateLimitError,
)
from gemini_parse_verifier import GeminiParseVerifier, RedisParseCache
from resume_rater import GeminiResumeRater, RedisRatingCache
from storage import PostgresStore, RedisTailorCache, StorageUnavailableError
import os
from pathlib import Path
from dotenv import load_dotenv
import json
from typing import List, Dict, Any
import logging
import re

MAX_RESUME_BYTES = 10 * 1024 * 1024  # 10MB
SUPPORTED_EXTENSIONS = (".pdf", ".docx", ".txt")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables from backend/.env
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

app = FastAPI()

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

messages_list: dict[int, MsgPayload] = {}

# Initialize resume parser, Redis cache, Postgres store, and Gemini tailor service
resume_parser = ResumeParser()
redis_cache = RedisTailorCache()
postgres_store = PostgresStore()
tailor_service = GeminiTailorService(cache=redis_cache)
parse_verifier = GeminiParseVerifier(cache=RedisParseCache())
resume_rater = GeminiResumeRater(cache=RedisRatingCache())

@app.get("/")
def root() -> dict[str, str]:
    return {"message": "Resume Analysis API"}


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "gemini_configured": bool(os.getenv("GEMINI_API_KEY")),
        "postgres": "connected" if postgres_store.ping() else "unavailable",
        "redis": "connected" if redis_cache.ping() else "unavailable",
    }

@app.get("/about")
def about() -> dict[str, str]:
    return {"message": "This API extracts key information from resumes and provides job description analysis."}

@app.post("/messages/{msg_name}/")
def add_msg(msg_name: str) -> dict[str, MsgPayload]:
    # Generate an ID for the item based on the highest ID in the messages_list
    msg_id = max(messages_list.keys()) + 1 if messages_list else 0
    messages_list[msg_id] = MsgPayload(msg_id=msg_id, msg_name=msg_name)

    return {"message": messages_list[msg_id]}

@app.get("/messages")
def message_items() -> dict[str, dict[int, MsgPayload]]:
    return {"messages:": messages_list}

@app.post("/api/parse-resume", response_model=ParseResumeResponse)
async def parse_resume_api(
    file: UploadFile = File(...),
    verify_with_gemini: bool = False,
) -> ParseResumeResponse:
    """Parse an uploaded resume (PDF, DOCX, TXT) locally, optionally verifying with Gemini."""
    filename = file.filename or ""
    if not filename.lower().endswith(SUPPORTED_EXTENSIONS):
        raise HTTPException(
            status_code=400,
            detail="Unsupported file format. Supported formats: PDF, DOCX, TXT.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > MAX_RESUME_BYTES:
        raise HTTPException(status_code=413, detail="File size exceeds 10MB limit.")

    try:
        logger.info(f"Parsing resume locally: {filename}")
        parsed = resume_parser.parse_bytes(content, filename)
        if verify_with_gemini and parsed.raw_text.strip():
            verified = parse_verifier.verify_and_correct(
                parsed.raw_text, parsed.profile
            )
            parsed.profile = verified.profile
            parsed.confidence_score = resume_parser.calculate_profile_confidence(
                verified.profile
            )
            parsed.ai_verification = verified.verification
        return parsed
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.error(f"Error parsing resume {filename}: {exc}")
        raise HTTPException(
            status_code=422,
            detail=f"Could not read resume file: {exc}",
        )


@app.post("/api/verify-parse", response_model=VerifyParseResponse)
async def verify_parse_api(payload: VerifyParseRequest) -> VerifyParseResponse:
    """Verify and auto-correct a parsed CandidateProfile against raw extracted resume text."""
    if not payload.raw_text.strip():
        raise HTTPException(status_code=400, detail="raw_text cannot be empty.")
    return parse_verifier.verify_and_correct(
        payload.raw_text,
        payload.parsed_profile,
        force_refresh=payload.force_refresh,
    )


@app.post("/api/validate-resume")
async def validate_resume_api(file: UploadFile = File(...)) -> Dict[str, Any]:
    """Validate uploaded resume extension and file size (PDF, DOCX, TXT up to 10MB)."""
    filename = file.filename or ""
    if not filename.lower().endswith(SUPPORTED_EXTENSIONS):
        return {
            "valid": False,
            "errors": ["Only PDF, DOCX, and TXT files are supported."],
            "suggestions": ["Export or save your resume as PDF, DOCX, or TXT."],
        }
    content = await file.read()
    if not content:
        return {
            "valid": False,
            "errors": ["Uploaded file is empty."],
            "suggestions": ["Please choose a non-empty resume file."],
        }
    if len(content) > MAX_RESUME_BYTES:
        return {
            "valid": False,
            "errors": ["File size too large (max 10MB)."],
            "suggestions": ["Please compress or reduce the file size."],
        }
    return {"valid": True, "errors": [], "suggestions": []}


@app.post("/api/analyze-jd", response_model=JDAnalysisResponse)
async def analyze_jd_api(payload: AnalyzeJDRequest) -> JDAnalysisResponse:
    """Analyze a job description locally with zero Gemini API calls."""
    if not payload.job_description.strip():
        raise HTTPException(status_code=400, detail="Job description cannot be empty.")
    return analyze_job_description_local(payload.job_description)


@app.post("/api/match-profile-jd", response_model=MatchGapReport)
async def match_profile_jd_api(payload: MatchProfileRequest) -> MatchGapReport:
    """Compute match score, skill evidence, and honest gaps locally (0 Gemini calls)."""
    if not payload.job_description.strip():
        raise HTTPException(status_code=400, detail="Job description cannot be empty.")
    return match_profile_to_jd(payload.profile, payload.job_description)


@app.post("/api/tailor-resume", response_model=TailorResumeResponse)
async def tailor_resume_api(payload: TailorResumeRequest) -> TailorResumeResponse:
    """Tailor a verified CandidateProfile to a JD using 1 cached Gemini call + local guardrail."""
    try:
        return tailor_service.tailor(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except ConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except RateLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc))
    except Exception as exc:
        logger.error(f"Error tailoring resume: {exc}")
        raise HTTPException(status_code=500, detail=f"Failed to tailor resume: {exc}")


@app.post("/api/rate-resume", response_model=RateResumeResponse)
async def rate_resume_api(payload: RateResumeRequest) -> RateResumeResponse:
    """Rate a CandidateProfile locally (0 AI calls) with optional cached Gemini recruiter critique."""
    try:
        return resume_rater.rate(
            payload.profile,
            payload.job_description,
            include_ai_critique=payload.include_ai_critique,
            force_refresh=payload.force_refresh,
        )
    except ConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except RateLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc))
    except Exception as exc:
        logger.error(f"Error rating resume: {exc}")
        raise HTTPException(status_code=500, detail=f"Failed to rate resume: {exc}")


# --- Phase 5 PostgreSQL Persistence Endpoints ---


@app.get("/api/profiles", response_model=List[SavedProfileSummary])
async def list_profiles_api() -> List[SavedProfileSummary]:
    try:
        return postgres_store.list_profiles()
    except StorageUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@app.post("/api/profiles", response_model=SavedProfileRecord)
async def save_profile_api(payload: SaveProfileRequest) -> SavedProfileRecord:
    try:
        return postgres_store.save_profile(payload)
    except StorageUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@app.get("/api/profiles/{profile_id}", response_model=SavedProfileRecord)
async def get_profile_api(profile_id: str) -> SavedProfileRecord:
    try:
        record = postgres_store.get_profile(profile_id)
    except StorageUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    if not record:
        raise HTTPException(status_code=404, detail="Saved profile not found.")
    return record


@app.delete("/api/profiles/{profile_id}")
async def delete_profile_api(profile_id: str) -> Dict[str, bool]:
    try:
        deleted = postgres_store.delete_profile(profile_id)
    except StorageUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    if not deleted:
        raise HTTPException(status_code=404, detail="Saved profile not found.")
    return {"deleted": True}


@app.get("/api/applications", response_model=List[SavedApplicationSummary])
async def list_applications_api() -> List[SavedApplicationSummary]:
    try:
        return postgres_store.list_applications()
    except StorageUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@app.post("/api/applications", response_model=SavedApplicationRecord)
async def save_application_api(
    payload: SaveApplicationRequest,
) -> SavedApplicationRecord:
    try:
        return postgres_store.save_application(payload)
    except StorageUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@app.get("/api/applications/{app_id}", response_model=SavedApplicationRecord)
async def get_application_api(app_id: str) -> SavedApplicationRecord:
    try:
        record = postgres_store.get_application(app_id)
    except StorageUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    if not record:
        raise HTTPException(status_code=404, detail="Saved application not found.")
    return record


@app.delete("/api/applications/{app_id}")
async def delete_application_api(app_id: str) -> Dict[str, bool]:
    try:
        deleted = postgres_store.delete_application(app_id)
    except StorageUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    if not deleted:
        raise HTTPException(status_code=404, detail="Saved application not found.")
    return {"deleted": True}


@app.post("/extract_resume")
async def extract_resume(file: UploadFile = File(...)) -> ResumeAnalysisResult:
    """Extract information from uploaded resume using local Python parser."""
    filename = file.filename or ""
    try:
        if not filename.lower().endswith(SUPPORTED_EXTENSIONS):
            raise HTTPException(
                status_code=400,
                detail="Supported formats are PDF, DOCX, and TXT.",
            )

        content = await file.read()
        logger.info(f"Processing resume file: {filename}")
        parsed = resume_parser.parse_bytes(content, filename)
        resume_info = resume_parser.to_legacy_resume_info(parsed)

        return ResumeAnalysisResult(
            extracted_info=resume_info,
            confidence_score=parsed.confidence_score,
            processing_errors=parsed.warnings,
        )

    except Exception as e:
        logger.error(f"Error processing resume: {str(e)}")
        return ResumeAnalysisResult(
            extracted_info=ResumeInfo(
                name="",
                contact_info={},
                work_experience=[],
                education=[],
                skills=[],
                languages=[],
                certifications=[],
                sections=[],
            ),
            confidence_score=0.0,
            processing_errors=[f"Error processing file: {str(e)}"],
        )

def calculate_confidence_score(resume_info: ResumeInfo) -> float:
    """Calculate confidence score based on extracted information completeness"""
    score = 0.0
    max_score = 100.0
    
    # Name (20 points)
    if resume_info.name.strip():
        score += 20
    
    # Contact info (20 points)
    contact_fields = [resume_info.contact_info.email, resume_info.contact_info.phone]
    filled_contact = sum(1 for field in contact_fields if field and field.strip())
    score += (filled_contact / len(contact_fields)) * 20
    
    # Work experience (25 points)
    if resume_info.work_experience:
        score += 25
    
    # Education (15 points)
    if resume_info.education:
        score += 15
    
    # Skills (10 points)
    if resume_info.skills:
        score += 10
    
    # Sections identified (10 points)
    if len(resume_info.sections) >= 3:
        score += 10
    elif len(resume_info.sections) >= 1:
        score += 5
    
    return min(score, max_score)

@app.post("/analyze_job_description")
async def analyze_job_description(job_description: str) -> JobDescriptionAnalysis:
    """Analyze job description using Python NLP libraries"""
    try:
        # Extract skills and qualifications using pattern matching
        skills = extract_skills_from_job_description(job_description)
        qualifications = extract_qualifications_from_job_description(job_description)
        
        return JobDescriptionAnalysis(
            skills=skills,
            qualifications=qualifications
        )
    
    except Exception as e:
        logger.error(f"Error analyzing job description: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error analyzing job description: {str(e)}")

def extract_skills_from_job_description(text: str) -> List[str]:
    """Extract technical skills from job description using pattern matching"""
    skills = []
    
    # Common technical skills patterns
    skill_patterns = [
        r'\b(python|java|javascript|react|angular|vue|node\.js|typescript|c\+\+|c#|php|ruby|go|rust|swift|kotlin)\b',
        r'\b(html|css|sass|scss|bootstrap|tailwind)\b',
        r'\b(mysql|postgresql|mongodb|redis|elasticsearch|oracle|sqlite)\b',
        r'\b(aws|azure|gcp|docker|kubernetes|jenkins|git|github|gitlab)\b',
        r'\b(machine learning|ai|artificial intelligence|deep learning|nlp|data science)\b',
        r'\b(rest|api|graphql|microservices|devops|ci/cd)\b',
        r'\b(linux|unix|windows|macos|bash|shell scripting)\b'
    ]
    
    text_lower = text.lower()
    for pattern in skill_patterns:
        matches = re.findall(pattern, text_lower, re.IGNORECASE)
        skills.extend(matches)
    
    # Look for skills in requirement sections
    requirement_sections = re.split(r'\n\s*(?:requirements?|qualifications?|skills?)\s*:?\s*\n', text, flags=re.IGNORECASE)
    if len(requirement_sections) > 1:
        for section in requirement_sections[1:]:
            lines = section.split('\n')[:10]  # First 10 lines of requirements
            for line in lines:
                line = line.strip()
                if line.startswith(('•', '-', '*', '◦')):
                    # Extract potential skills from bullet points
                    for pattern in skill_patterns:
                        matches = re.findall(pattern, line, re.IGNORECASE)
                        skills.extend(matches)
    
    # Remove duplicates and return
    return list(set(skills))

def extract_qualifications_from_job_description(text: str) -> List[str]:
    """Extract qualifications and requirements from job description"""
    qualifications = []
    
    # Experience patterns
    experience_patterns = [
        r'(\d+\+?\s*years?\s*(?:of\s*)?experience)',
        r'(bachelor\'?s?\s*degree|master\'?s?\s*degree|phd|doctorate)',
        r'(experience\s+(?:with|in)\s+[^.\n]+)',
        r'(proven\s+track\s+record\s+[^.\n]+)',
        r'(strong\s+(?:knowledge|understanding)\s+of\s+[^.\n]+)'
    ]
    
    for pattern in experience_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        qualifications.extend(matches)
    
    # Extract from requirements sections
    requirement_sections = re.split(r'\n\s*(?:requirements?|qualifications?|must\s+have)\s*:?\s*\n', text, flags=re.IGNORECASE)
    if len(requirement_sections) > 1:
        for section in requirement_sections[1:]:
            lines = section.split('\n')[:15]  # First 15 lines of requirements
            for line in lines:
                line = line.strip()
                if line.startswith(('•', '-', '*', '◦')) and len(line) > 10:
                    qualifications.append(line.lstrip('•-*◦ '))
    
    return qualifications[:10]  # Return top 10 qualifications

@app.post("/match_resume_job")
async def match_resume_job(resume_info: ResumeInfo, job_description: str) -> Dict[str, Any]:
    """Match resume with job description using Python-based analysis"""
    try:
        # Extract job requirements
        job_analysis = await analyze_job_description(job_description)
        
        # Extract resume skills
        resume_skills = [skill.lower() for skill in resume_info.skills]
        job_skills = [skill.lower() for skill in job_analysis.skills]
        
        # Calculate skill matching
        matching_skills = list(set(resume_skills) & set(job_skills))
        missing_skills = list(set(job_skills) - set(resume_skills))
        
        # Calculate experience matching score
        experience_score = calculate_experience_score(resume_info.work_experience, job_analysis.qualifications)
        
        # Calculate education matching score
        education_score = calculate_education_score(resume_info.education, job_analysis.qualifications)
        
        # Calculate overall matching score
        skill_match_ratio = len(matching_skills) / len(job_skills) if job_skills else 0
        overall_score = (skill_match_ratio * 50) + (experience_score * 30) + (education_score * 20)
        overall_score = min(100, max(0, overall_score))
        
        # Generate recommendations
        recommendations = generate_recommendations(missing_skills, resume_info, job_analysis)
        
        return {
            "matching_score": round(overall_score, 2),
            "matching_skills": matching_skills,
            "missing_skills": missing_skills,
            "experience_score": round(experience_score, 2),
            "education_score": round(education_score, 2),
            "recommendations": recommendations,
            "summary": f"The candidate matches {len(matching_skills)}/{len(job_skills)} required technical skills."
        }
    
    except Exception as e:
        logger.error(f"Error matching resume to job: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error matching resume to job: {str(e)}")

def calculate_experience_score(work_experience: List[WorkExperience], qualifications: List[str]) -> float:
    """Calculate experience matching score"""
    if not work_experience:
        return 0.0
    
    score = 50.0  # Base score for having work experience
    
    # Check for relevant experience years
    total_years = 0
    for exp in work_experience:
        years = extract_years_from_duration(exp.duration)
        total_years += years
    
    # Look for experience requirements in qualifications
    required_years = 0
    for qual in qualifications:
        year_match = re.search(r'(\d+)\+?\s*years?', qual, re.IGNORECASE)
        if year_match:
            required_years = max(required_years, int(year_match.group(1)))
    
    if required_years > 0:
        experience_ratio = min(total_years / required_years, 1.0)
        score += experience_ratio * 50
    else:
        # If no specific years mentioned, give points for having experience
        score += min(total_years * 10, 50)
    
    return min(score, 100.0)

def calculate_education_score(education: List[Education], qualifications: List[str]) -> float:
    """Calculate education matching score"""
    if not education:
        return 0.0
    
    score = 30.0  # Base score for having education
    
    # Check for degree requirements
    for qual in qualifications:
        qual_lower = qual.lower()
        for edu in education:
            edu_degree_lower = edu.degree.lower()
            if any(degree in qual_lower for degree in ['bachelor', 'master', 'phd', 'doctorate']):
                if any(degree in edu_degree_lower for degree in ['bachelor', 'master', 'phd', 'doctorate']):
                    score += 70
                    break
    
    return min(score, 100.0)

def extract_years_from_duration(duration: str) -> int:
    """Extract years of experience from duration string"""
    if not duration:
        return 0
    
    # Look for year patterns
    year_patterns = [
        r'(\d+)\s*years?',
        r'(\d{4})\s*-\s*(\d{4})',
        r'(\d{4})\s*-\s*present'
    ]
    
    for pattern in year_patterns:
        match = re.search(pattern, duration, re.IGNORECASE)
        if match:
            if len(match.groups()) == 1:
                return int(match.group(1))
            elif len(match.groups()) == 2:
                start_year = int(match.group(1))
                end_year = int(match.group(2)) if match.group(2).isdigit() else 2024
                return max(0, end_year - start_year)
    
    return 1  # Default to 1 year if duration exists but can't parse

def generate_recommendations(missing_skills: List[str], resume_info: ResumeInfo, job_analysis: JobDescriptionAnalysis) -> List[str]:
    """Generate recommendations for the candidate"""
    recommendations = []
    
    if missing_skills:
        recommendations.append(f"Consider learning these missing technical skills: {', '.join(missing_skills[:5])}")
    
    if not resume_info.certifications:
        recommendations.append("Consider obtaining relevant certifications to strengthen your profile")
    
    if len(resume_info.work_experience) < 2:
        recommendations.append("Gain more relevant work experience in the field")
    
    if not resume_info.summary:
        recommendations.append("Add a professional summary to highlight your key strengths")
    
    if len(resume_info.skills) < 5:
        recommendations.append("Expand your technical skills section to include more relevant technologies")
    
    return recommendations[:5]  # Return top 5 recommendations

@app.get("/resume_sections/{resume_id}")
async def get_resume_sections(resume_id: str) -> Dict[str, Any]:
    """Get detailed section breakdown of a parsed resume"""
    # This would typically fetch from a database
    # For now, return a sample response
    return {
        "message": "Resume sections endpoint - would fetch detailed sections from database",
        "resume_id": resume_id
    }

@app.post("/validate_resume")
async def validate_resume(file: UploadFile = File(...)) -> Dict[str, Any]:
    """Validate resume format and provide feedback"""
    try:
        if not file.filename.lower().endswith('.pdf'):
            return {
                "valid": False,
                "errors": ["Only PDF files are supported"],
                "suggestions": ["Please convert your resume to PDF format"]
            }
        
        content = await file.read()
        if len(content) > 10 * 1024 * 1024:  # 10MB limit
            return {
                "valid": False,
                "errors": ["File size too large (max 10MB)"],
                "suggestions": ["Please reduce the file size or compress the PDF"]
            }
        
        return {
            "valid": True,
            "errors": [],
            "suggestions": []
        }
    
    except Exception as e:
        return {
            "valid": False,
            "errors": [f"Error validating file: {str(e)}"],
            "suggestions": ["Please try uploading a different file"]
        }
