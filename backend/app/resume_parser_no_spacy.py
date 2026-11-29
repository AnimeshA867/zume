import re
import pdfplumber
import nltk
from nltk.tokenize import sent_tokenize, word_tokenize
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
from nltk.tag import pos_tag
from typing import List, Dict, Optional
from models import ResumeInfo, ContactInfo, WorkExperience, Education, ResumeSection
import logging
from datetime import datetime
import phonenumbers
from textblob import TextBlob
import pandas as pd

# Download required NLTK data
def download_nltk_data():
    """Download required NLTK data if not present"""
    try:
        nltk.data.find('tokenizers/punkt')
    except LookupError:
        nltk.download('punkt')

    try:
        nltk.data.find('corpora/stopwords')
    except LookupError:
        nltk.download('stopwords')
        
    try:
        nltk.data.find('taggers/averaged_perceptron_tagger')
    except LookupError:
        nltk.download('averaged_perceptron_tagger')
        
    try:
        nltk.data.find('corpora/wordnet')
    except LookupError:
        nltk.download('wordnet')

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ResumeParser:
    def __init__(self):
        # Download NLTK data
        download_nltk_data()
        
        # Initialize NLTK components
        self.lemmatizer = WordNetLemmatizer()
        try:
            self.stop_words = set(stopwords.words('english'))
        except LookupError:
            self.stop_words = set()
        
        # Section headers patterns
        self.section_patterns = {
            'personal_info': [
                r'\b(personal\s+information|contact\s+information|personal\s+details)\b',
                r'\b(name|address|phone|email|contact)\b'
            ],
            'summary': [
                r'\b(summary|profile|objective|career\s+objective|professional\s+summary)\b',
                r'\b(about\s+me|overview|professional\s+profile)\b'
            ],
            'experience': [
                r'\b(work\s+experience|professional\s+experience|employment|career\s+history)\b',
                r'\b(experience|employment\s+history|work\s+history|professional\s+background)\b'
            ],
            'education': [
                r'\b(education|academic\s+background|qualifications|degrees)\b',
                r'\b(educational\s+background|academic\s+qualifications)\b'
            ],
            'skills': [
                r'\b(skills|technical\s+skills|core\s+competencies|areas\s+of\s+expertise)\b',
                r'\b(technologies|proficiencies|capabilities|technical\s+proficiencies)\b'
            ],
            'certifications': [
                r'\b(certifications|certificates|licenses|professional\s+certifications)\b',
                r'\b(awards|honors|achievements)\b'
            ],
            'languages': [
                r'\b(languages|language\s+skills|linguistic\s+abilities)\b'
            ],
            'projects': [
                r'\b(projects|personal\s+projects|notable\s+projects|key\s+projects)\b'
            ]
        }
        
        # Contact patterns
        self.contact_patterns = {
            'email': r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
            'phone': r'(\+\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}',
            'linkedin': r'(?:linkedin\.com/in/|linkedin\.com/pub/)([A-Za-z0-9\-]+)',
            'github': r'(?:github\.com/)([A-Za-z0-9\-]+)'
        }
        
        # Common technical skills
        self.technical_skills = {
            'programming_languages': [
                'python', 'java', 'javascript', 'typescript', 'c++', 'c#', 'php', 'ruby', 'go', 'rust', 
                'swift', 'kotlin', 'scala', 'r', 'matlab', 'perl', 'lua', 'dart', 'elixir', 'clojure'
            ],
            'web_technologies': [
                'html', 'css', 'react', 'angular', 'vue', 'node.js', 'express', 'django', 'flask', 
                'spring', 'laravel', 'bootstrap', 'tailwind', 'sass', 'scss', 'jquery', 'ajax'
            ],
            'databases': [
                'mysql', 'postgresql', 'mongodb', 'redis', 'elasticsearch', 'oracle', 'sqlite', 
                'cassandra', 'dynamodb', 'neo4j', 'couchdb', 'mariadb'
            ],
            'cloud_devops': [
                'aws', 'azure', 'gcp', 'docker', 'kubernetes', 'jenkins', 'terraform', 'ansible', 
                'puppet', 'chef', 'gitlab', 'github', 'bitbucket', 'circleci', 'travis'
            ],
            'tools_frameworks': [
                'git', 'linux', 'unix', 'bash', 'powershell', 'vim', 'vscode', 'intellij', 
                'eclipse', 'postman', 'jira', 'confluence', 'slack', 'teams'
            ]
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
        phone_matches = re.findall(self.contact_patterns['phone'], text)
        if phone_matches:
            # Take the first valid phone number
            for phone_match in phone_matches:
                try:
                    # Clean and validate phone number
                    phone_str = ''.join(phone_match) if isinstance(phone_match, tuple) else phone_match
                    parsed = phonenumbers.parse(phone_str, 'US')  # Default to US
                    if phonenumbers.is_valid_number(parsed):
                        contact_info.phone = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.NATIONAL)
                        break
                except:
                    # If parsing fails, use raw match
                    contact_info.phone = phone_str
                    break
        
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
        """Extract name from resume text using rule-based approach"""
        lines = text.split('\n')
        
        # First, try to find name in the first few lines
        for i, line in enumerate(lines[:10]):
            line = line.strip()
            if not line:
                continue
                
            # Skip lines that look like headers, contact info, or common resume words
            skip_patterns = [
                r'resume|cv|curriculum\s+vitae',
                r'email|phone|address|linkedin|github',
                r'^\d+|@|\+\d+|\(\d+\)',
                r'^(summary|objective|experience|education|skills)'
            ]
            
            if any(re.search(pattern, line, re.IGNORECASE) for pattern in skip_patterns):
                continue
            
            # Check if line looks like a name (2-4 words, mostly alphabetic)
            words = line.split()
            if 2 <= len(words) <= 4:
                if all(word.replace('.', '').replace(',', '').isalpha() for word in words):
                    # Additional check: should not be all uppercase (unless it's a proper name format)
                    if not line.isupper() or any(len(word) > 1 for word in words):
                        return line
        
        # Fallback: use TextBlob to identify proper nouns
        try:
            blob = TextBlob(text[:500])  # First 500 characters
            proper_nouns = [word for word, pos in blob.tags if pos == 'NNP']
            if len(proper_nouns) >= 2:
                return ' '.join(proper_nouns[:2])
        except:
            pass
        
        return ""

    def extract_work_experience(self, experience_lines: List[str]) -> List[WorkExperience]:
        """Extract work experience from section lines"""
        experiences = []
        current_exp = None
        
        for line in experience_lines:
            line = line.strip()
            if not line:
                continue
            
            # Look for patterns indicating a new job entry
            # Pattern 1: Position at Company (Date - Date)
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
                # Pattern 2: Company Name followed by position
                company_indicators = ['inc', 'llc', 'corp', 'ltd', 'company', 'technologies', 'systems', 'solutions']
                if any(indicator in line.lower() for indicator in company_indicators) and not current_exp:
                    current_exp = WorkExperience(
                        company=line,
                        position="",
                        duration=""
                    )
                # Check if it's a date pattern
                elif re.search(r'\b(\d{4}\s*-\s*\d{4}|\d{4}\s*-\s*present|present|\d{1,2}/\d{4}\s*-\s*\d{1,2}/\d{4})', line, re.IGNORECASE):
                    if current_exp:
                        current_exp.duration = line
                elif current_exp and line.startswith(('•', '-', '*', '○', '◦')):
                    # This is a responsibility bullet point
                    current_exp.responsibilities.append(line.lstrip('•-*○◦ '))
                elif current_exp and not current_exp.position and not any(char.isdigit() for char in line):
                    # This might be the position if we don't have one yet
                    current_exp.position = line
        
        if current_exp:
            experiences.append(current_exp)
        
        return experiences

    def extract_education(self, education_lines: List[str]) -> List[Education]:
        """Extract education information from section lines"""
        educations = []
        current_edu = None
        
        degree_keywords = [
            'bachelor', 'master', 'phd', 'doctorate', 'diploma', 'certificate',
            'b.s.', 'm.s.', 'b.a.', 'm.a.', 'b.sc.', 'm.sc.', 'mba', 'md', 'jd'
        ]
        
        institution_keywords = ['university', 'college', 'institute', 'school', 'academy']
        
        for line in education_lines:
            line = line.strip()
            if not line:
                continue
            
            # Check if line contains degree information
            line_lower = line.lower()
            if any(degree in line_lower for degree in degree_keywords):
                if current_edu:
                    educations.append(current_edu)
                
                current_edu = Education(
                    degree=line,
                    institution="",
                    year=""
                )
            elif current_edu and any(inst in line_lower for inst in institution_keywords):
                current_edu.institution = line
            elif current_edu and re.search(r'\b(19|20)\d{2}\b', line):
                # Extract year
                year_match = re.search(r'\b(19|20)\d{2}\b', line)
                current_edu.year = year_match.group()
            elif not current_edu and any(inst in line_lower for inst in institution_keywords):
                # Start with institution if no degree found yet
                current_edu = Education(
                    institution=line,
                    degree="",
                    year=""
                )
        
        if current_edu:
            educations.append(current_edu)
        
        return educations

    def extract_skills(self, skills_lines: List[str]) -> List[str]:
        """Extract and normalize skills from section lines"""
        skills = set()
        
        # Flatten all technical skills for matching
        all_tech_skills = []
        for category in self.technical_skills.values():
            all_tech_skills.extend(category)
        
        for line in skills_lines:
            line = line.strip()
            if not line:
                continue
            
            # Split by common delimiters
            line_skills = re.split(r'[,;|•\-\n\t]', line)
            for skill in line_skills:
                skill = skill.strip().lower()
                if skill and len(skill) > 1:
                    # Check if it's a known technical skill
                    if skill in all_tech_skills:
                        skills.add(skill.title())
                    elif len(skill) > 2:  # Add other skills that are long enough
                        skills.add(skill.title())
        
        return list(skills)

    def extract_languages(self, language_lines: List[str]) -> List[str]:
        """Extract languages from section lines"""
        languages = []
        common_languages = [
            'english', 'spanish', 'french', 'german', 'italian', 'portuguese', 'chinese', 
            'japanese', 'korean', 'arabic', 'hindi', 'russian', 'dutch', 'swedish', 
            'norwegian', 'danish', 'finnish', 'polish', 'turkish', 'greek'
        ]
        
        for line in language_lines:
            line = line.strip()
            if not line:
                continue
                
            # Split by common delimiters
            line_languages = re.split(r'[,;|•\-\n\t]', line.lower())
            for lang in line_languages:
                lang = lang.strip()
                if lang in common_languages or len(lang) > 3:
                    languages.append(lang.title())
        
        return list(set(languages))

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
                languages = self.extract_languages(sections['languages'])
            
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
