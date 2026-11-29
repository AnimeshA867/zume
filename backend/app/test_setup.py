#!/usr/bin/env python3
"""
Test script to verify the resume parser setup
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from resume_parser import ResumeParser
import tempfile

def test_resume_parser():
    """Test the resume parser with a sample PDF"""
    print("Testing Resume Parser...")
    
    try:
        # Initialize parser
        parser = ResumeParser()
        print("✓ Resume parser initialized successfully")
        
        # Create a sample PDF content for testing
        sample_text = """
John Doe
Email: john.doe@example.com
Phone: (555) 123-4567

PROFESSIONAL SUMMARY
Experienced software developer with 5 years of experience in Python and web development.

WORK EXPERIENCE
Senior Software Developer at Tech Corp (2020-2023)
- Developed web applications using Python and Django
- Led a team of 3 developers
- Implemented CI/CD pipelines

Software Developer at StartupXYZ (2018-2020)
- Built REST APIs using Flask
- Worked with PostgreSQL databases

EDUCATION
Bachelor of Science in Computer Science
University of Technology (2014-2018)

SKILLS
Python, JavaScript, React, Django, Flask, PostgreSQL, Git, Docker

CERTIFICATIONS
AWS Certified Developer Associate (2021)
"""
        
        # Test text processing methods
        sections = parser.identify_sections(sample_text)
        print(f"✓ Sections identified: {list(sections.keys())}")
        
        contact_info = parser.extract_contact_info(sample_text)
        print(f"✓ Contact info extracted: {contact_info.email}, {contact_info.phone}")
        
        name = parser.extract_name(sample_text)
        print(f"✓ Name extracted: {name}")
        
        print("✓ All tests passed successfully!")
        return True
        
    except Exception as e:
        print(f"✗ Test failed: {str(e)}")
        return False

def check_dependencies():
    """Check if all required dependencies are available"""
    print("Checking dependencies...")
    
    try:
        import nltk
        print("✓ NLTK installed")
        
        # Check for NLTK data
        try:
            nltk.data.find('tokenizers/punkt')
            print("✓ NLTK punkt tokenizer available")
        except LookupError:
            print("✗ NLTK punkt tokenizer not found")
            return False
            
    except ImportError:
        print("✗ NLTK not installed")
        return False
    
    try:
        import pdfplumber
        print("✓ pdfplumber installed")
    except ImportError:
        print("✗ pdfplumber not installed")
        return False
    
    try:
        import fastapi
        print("✓ FastAPI installed")
    except ImportError:
        print("✗ FastAPI not installed")
        return False
        
    try:
        import textblob
        print("✓ TextBlob installed")
    except ImportError:
        print("✗ TextBlob not installed")
        return False
        
    try:
        import phonenumbers
        print("✓ phonenumbers installed")
    except ImportError:
        print("✗ phonenumbers not installed")
        return False
    
    return True

if __name__ == "__main__":
    print("Resume Parser Setup Test")
    print("=" * 40)
    
    if not check_dependencies():
        print("\n❌ Some dependencies are missing. Please run setup.sh first.")
        sys.exit(1)
    
    print("\n" + "=" * 40)
    
    if test_resume_parser():
        print("\n🎉 Setup verification completed successfully!")
        print("You can now run the server with: uvicorn main:app --reload")
    else:
        print("\n❌ Setup verification failed. Please check the error messages above.")
        sys.exit(1)
