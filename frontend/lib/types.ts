export interface PersonalInfo {
  name: string;
  headline: string;
  email: string;
  phone: string;
  location: string;
  linkedin: string;
  github: string;
  website: string;
}

export interface ExperienceEntry {
  id: string;
  position: string;
  company: string;
  location: string;
  duration: string;
  bullets: string[];
}

export interface EducationEntry {
  id: string;
  institution: string;
  degree: string;
  field: string;
  duration: string;
  gpa: string;
  highlights: string[];
}

export interface ProjectEntry {
  id: string;
  name: string;
  role: string;
  duration: string;
  url: string;
  technologies: string[];
  bullets: string[];
}

export interface CertificationEntry {
  name: string;
  issuer: string;
  date: string;
  url?: string;
}

export interface CustomSection {
  id: string;
  title: string;
  items: string[];
  raw_text: string;
}

export interface CandidateProfile {
  personal: PersonalInfo;
  summary: string;
  experience: ExperienceEntry[];
  education: EducationEntry[];
  projects: ProjectEntry[];
  skills: string[];
  certifications: CertificationEntry[];
  languages: string[];
  custom_sections: CustomSection[];
}

export interface ParseVerificationMeta {
  status: "verified" | "corrected" | "skipped" | "error";
  is_accurate: boolean;
  issues_found: string[];
  model_used: string;
  cached: boolean;
}

export interface ParseResumeResponse {
  profile: CandidateProfile;
  raw_text: string;
  source_format: string;
  detected_sections: string[];
  confidence_score: number;
  warnings: string[];
  ai_verification?: ParseVerificationMeta | null;
}

export interface JDAnalysisResponse {
  role_title: string;
  company_name?: string;
  contact_emails?: string[];
  required_skills: string[];
  preferred_skills: string[];
  responsibilities: string[];
  qualifications: string[];
  keywords: string[];
  min_years_experience: number | null;
  education_requirement: string;
}

export interface SkillMatch {
  skill: string;
  evidence_locations: string[];
}

export interface ATSCheck {
  id: string;
  label: string;
  passed: boolean;
  detail: string;
}

export interface MatchGapReport {
  overall_score: number;
  required_match_ratio: number;
  matched_required_skills: SkillMatch[];
  missing_required_skills: string[];
  matched_preferred_skills: SkillMatch[];
  missing_preferred_skills: string[];
  estimated_years_experience: number;
  experience_alignment: string;
  education_alignment: string;
  ats_checks: ATSCheck[];
  summary: string;
  jd_analysis: JDAnalysisResponse;
}

export interface TailorChange {
  section: string;
  entry_id: string;
  reason: string;
  before: string;
  after: string;
}

export interface VerificationReport {
  passed: boolean;
  blocked_additions: string[];
  warnings: string[];
}

export interface TailorResumeRequest {
  profile: CandidateProfile;
  job_description: string;
  focus_notes?: string;
  force_refresh?: boolean;
}

export interface TailorResumeResponse {
  tailored_profile: CandidateProfile;
  changes: TailorChange[];
  before_match: MatchGapReport;
  after_match: MatchGapReport;
  verification: VerificationReport;
  model_used: string;
  cached: boolean;
}

export type TemplateId = "editorial" | "executive" | "minimal";

export type StudioStep = "profile" | "jd" | "tailor";

export interface SavedProfileSummary {
  id: string;
  label: string;
  candidate_name: string;
  headline: string;
  updated_at: string;
}

export interface SavedProfileRecord extends SavedProfileSummary {
  profile: CandidateProfile;
}

export interface SavedApplicationSummary {
  id: string;
  role_title: string;
  company_hint: string;
  before_score: number;
  after_score: number;
  model_used: string;
  created_at: string;
}

export interface SavedApplicationRecord extends SavedApplicationSummary {
  job_description: string;
  base_profile: CandidateProfile;
  tailor_response: TailorResumeResponse;
}

export interface RatingCategory {
  id: string;
  label: string;
  score: number;
  max_score: number;
  status: "strong" | "fair" | "weak" | string;
  detail: string;
}

export interface AIRecruiterCritique {
  verdict: string;
  top_strengths: string[];
  priority_fixes: string[];
  model_used: string;
  cached: boolean;
}

export interface RateResumeResponse {
  overall_score: number;
  grade: string;
  summary: string;
  categories: RatingCategory[];
  strengths: string[];
  improvements: string[];
  ai_critique?: AIRecruiterCritique | null;
}

export function isProfileEmpty(profile: CandidateProfile): boolean {
  const p = profile.personal;
  return (
    !p.name.trim() &&
    !p.email.trim() &&
    !profile.summary.trim() &&
    profile.experience.length === 0 &&
    profile.education.length === 0 &&
    profile.projects.length === 0 &&
    profile.skills.length === 0
  );
}
