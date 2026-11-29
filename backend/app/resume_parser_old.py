import re
import pdfplumber
import spacy
import nltk
from typing import List, Dict, Tuple, Optional
from models import ResumeInfo, ContactInfo, WorkExperience, Education, ResumeSection
import logging
from datetime import datetime

# Download required NLTK data
try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt')

try:
    nltk.data.find('corpora/stopwords')
except LookupError:
    nltk.download('stopwords')

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ResumeParser:
    def __init__(self):
        try:
            # Load spaCy model
            self.nlp = spacy.load("en_core_web_sm")
        except OSError:
            logger.warning("spaCy model 'en_core_web_sm' not found. Install with: python -m spacy download en_core_web_sm")
            self.nlp = None
        
        # Section headers patterns
        self.section_patterns = {
            'personal_info': [
                r'\b(personal\s+information|contact\s+information|personal\s+details)\b',
                r'\b(name|address|phone|email|contact)\b'
            ],
            'summary': [
                r'\b(summary|profile|objective|career\s+objective|professional\s+summary)\b',
                r'\b(about\s+me|overview)\b'
            ],
            'experience': [
                r'\b(work\s+experience|professional\s+experience|employment|career\s+history)\b',
                r'\b(experience|employment\s+history|work\s+history)\b'
            ],
            'education': [
                r'\b(education|academic\s+background|qualifications|degrees)\b',
                r'\b(educational\s+background|academic\s+qualifications)\b'
            ],
            'skills': [
                r'\b(skills|technical\s+skills|core\s+competencies|areas\s+of\s+expertise)\b',
                r'\b(technologies|proficiencies|capabilities)\b'
            ],
            'certifications': [
                r'\b(certifications|certificates|licenses|professional\s+certifications)\b',
                r'\b(awards|honors|achievements)\b'
            ],
            'languages': [
                r'\b(languages|language\s+skills|linguistic\s+abilities)\b'
            ],
            'projects': [
                r'\b(projects|personal\s+projects|notable\s+projects)\b'
            ]
        }
        
        # Contact patterns
        self.contact_patterns = {
            'email': r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
            'phone': r'(\+\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}',
            'linkedin': r'(?:linkedin\.com/in/|linkedin\.com/pub/)([A-Za-z0-9\-]+)',
            'github': r'(?:github\.com/)([A-Za-z0-9\-]+)'
        }

    def extract_text_from_pdf(self, file_path: str) -> str:
        """Extract text from PDF file using pdfplumber"""
        try:
            with pdfplumber.open(file_path) as pdf:
                text = ""
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
            return text
        except Exception as e:
            logger.error(f"Error extracting text from PDF: {str(e)}")
            raise

    def identify_sections(self, text: str) -> Dict[str, List[str]]:
        """Identify and extract different sections from resume text"""
        sections = {}
        lines = text.split('\n')
        current_section = 'unknown'
        section_content = []
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
                
            # Check if line is a section header
            section_found = False
            for section_name, patterns in self.section_patterns.items():
                for pattern in patterns:
                    if re.search(pattern, line, re.IGNORECASE):
                        # Save previous section
                        if section_content:
                            if current_section not in sections:
                                sections[current_section] = []
                            sections[current_section].extend(section_content)
                        
                        # Start new section
                        current_section = section_name
                        section_content = []
                        section_found = True
                        break
                if section_found:
                    break
            
            if not section_found:
                section_content.append(line)
        
        # Add the last section
        if section_content:
            if current_section not in sections:
                sections[current_section] = []
            sections[current_section].extend(section_content)
        
        return sections

    def extract_contact_info(self, text: str) -> ContactInfo:
        """Extract contact information from text"""
        contact_info = ContactInfo()
        
        # Extract email
        email_match = re.search(self.contact_patterns['email'], text, re.IGNORECASE)
        if email_match:
            contact_info.email = email_match.group()
        
        # Extract phone
        phone_match = re.search(self.contact_patterns['phone'], text)
        if phone_match:
            contact_info.phone = phone_match.group()
        
        # Extract LinkedIn
        linkedin_match = re.search(self.contact_patterns['linkedin'], text, re.IGNORECASE)
        if linkedin_match:
            contact_info.linkedin = f"linkedin.com/in/{linkedin_match.group(1)}"
        
        # Extract GitHub
        github_match = re.search(self.contact_patterns['github'], text, re.IGNORECASE)
        if github_match:
            contact_info.github = f"github.com/{github_match.group(1)}"
        
        return contact_info

    def extract_name(self, text: str) -> str:
        """Extract name from resume text"""
        if self.nlp is None:
            # Fallback: assume first non-empty line contains name
            lines = text.split('\n')
            for line in lines:
                line = line.strip()
                if line and not re.search(r'(resume|cv|curriculum\s+vitae)', line, re.IGNORECASE):
                    return line
            return ""
        
        # Use spaCy to identify person names
        doc = self.nlp(text[:1000])  # Process first 1000 characters
        for ent in doc.ents:
            if ent.label_ == "PERSON":
                return ent.text
        
        # Fallback method
        lines = text.split('\n')
        for line in lines[:5]:  # Check first 5 lines
            line = line.strip()
            if line and len(line.split()) <= 4 and not any(char.isdigit() for char in line):
                if not re.search(r'(resume|cv|email|phone|address)', line, re.IGNORECASE):
                    return line
        
        return ""

    def extract_work_experience(self, experience_lines: List[str]) -> List[WorkExperience]:
        """Extract work experience from section lines"""
        experiences = []
        current_exp = None
        
        for line in experience_lines:
            line = line.strip()
            if not line:
                continue
            
            # Look for company and position patterns
            # Pattern: Position at Company (Date - Date)
            position_company_pattern = r'^(.+?)\s+at\s+(.+?)(?:\s+\((.+?)\))?$'
            match = re.search(position_company_pattern, line, re.IGNORECASE)
            
            if match:
                if current_exp:
                    experiences.append(current_exp)
                
                current_exp = WorkExperience(
                    position=match.group(1).strip(),
                    company=match.group(2).strip(),
                    duration=match.group(3).strip() if match.group(3) else ""
                )
            else:
                # Check if it's a date pattern
                date_pattern = r'\b(\d{4}\s*-\s*\d{4}|\d{4}\s*-\s*present|present|\d{1,2}/\d{4}\s*-\s*\d{1,2}/\d{4})'
                if re.search(date_pattern, line, re.IGNORECASE):
                    if current_exp:
                        current_exp.duration = line
                elif current_exp and line.startswith(('•', '-', '*')):
                    # This is a responsibility bullet point
                    current_exp.responsibilities.append(line.lstrip('•-* '))
                elif not current_exp and line:
                    # Start new experience if no current one
                    current_exp = WorkExperience(
                        company=line,
                        position="",
                        duration=""
                    )
        
        if current_exp:
            experiences.append(current_exp)
        
        return experiences

    def extract_education(self, education_lines: List[str]) -> List[Education]:
        """Extract education information from section lines"""
        educations = []
        current_edu = None
        
        for line in education_lines:
            line = line.strip()
            if not line:
                continue
            
            # Look for degree patterns
            degree_pattern = r'\b(bachelor|master|phd|doctorate|diploma|certificate|b\.?s\.?|m\.?s\.?|b\.?a\.?|m\.?a\.?)\b'
            if re.search(degree_pattern, line, re.IGNORECASE):
                if current_edu:
                    educations.append(current_edu)
                
                current_edu = Education(
                    degree=line,
                    institution="",
                    year=""
                )
            elif current_edu and re.search(r'\b(university|college|institute|school)\b', line, re.IGNORECASE):
                current_edu.institution = line
            elif current_edu and re.search(r'\b(19|20)\d{2}\b', line):
                current_edu.year = line
            elif not current_edu and line:
                # If no pattern matched, treat as institution
                current_edu = Education(
                    institution=line,
                    degree="",
                    year=""
                )
        
        if current_edu:
            educations.append(current_edu)
        
        return educations

    def extract_skills(self, skills_lines: List[str]) -> List[str]:
        """Extract skills from section lines"""
        skills = []
        
        for line in skills_lines:
            line = line.strip()
            if not line:
                continue
            
            # Split by common delimiters
            line_skills = re.split(r'[,;|•\-\n]', line)
            for skill in line_skills:
                skill = skill.strip()
                if skill and len(skill) > 1:
                    skills.append(skill)
        
        return skills

    def parse_resume(self, file_path: str) -> ResumeInfo:
        """Main method to parse resume and extract all information"""
        try:
            # Extract text from PDF
            text = self.extract_text_from_pdf(file_path)
            
            # Identify sections
            sections = self.identify_sections(text)
            
            # Extract basic information
            name = self.extract_name(text)
            contact_info = self.extract_contact_info(text)
            
            # Extract work experience
            work_experience = []
            if 'experience' in sections:
                work_experience = self.extract_work_experience(sections['experience'])
            
            # Extract education
            education = []
            if 'education' in sections:
                education = self.extract_education(sections['education'])
            
            # Extract skills
            skills = []
            if 'skills' in sections:
                skills = self.extract_skills(sections['skills'])
            
            # Extract certifications
            certifications = []
            if 'certifications' in sections:
                certifications = self.extract_skills(sections['certifications'])
            
            # Extract languages
            languages = []
            if 'languages' in sections:
                languages = self.extract_skills(sections['languages'])
            
            # Extract summary
            summary = ""
            if 'summary' in sections:
                summary = " ".join(sections['summary'])
            
            # Create resume sections for detailed view
            resume_sections = []
            for section_name, content in sections.items():
                resume_sections.append(ResumeSection(
                    section_name=section_name,
                    content=content,
                    raw_text="\n".join(content)
                ))
            
            return ResumeInfo(
                name=name,
                contact_info=contact_info,
                work_experience=work_experience,
                education=education,
                skills=skills,
                languages=languages,
                certifications=certifications,
                sections=resume_sections,
                summary=summary
            )
            
        except Exception as e:
            logger.error(f"Error parsing resume: {str(e)}")
            raise
