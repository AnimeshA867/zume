import type {
  CandidateProfile,
  JDAnalysisResponse,
  MatchGapReport,
  ParseResumeResponse,
  ParseVerificationMeta,
  RateResumeResponse,
  SavedApplicationRecord,
  SavedApplicationSummary,
  SavedProfileRecord,
  SavedProfileSummary,
  TailorResumeRequest,
  TailorResumeResponse,
} from "./types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface HealthStatus {
  status: string;
  gemini_configured: boolean;
  postgres?: "connected" | "unavailable";
  redis?: "connected" | "unavailable";
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") {
        message = data.detail;
      }
    } catch {
      // Ignore JSON parse failures on error responses
    }
    throw new Error(message);
  }
  return (await res.json()) as T;
}

export async function checkHealth(): Promise<HealthStatus> {
  const res = await fetch(`${API_BASE_URL}/health`, {
    method: "GET",
    cache: "no-store",
  });
  return handleResponse<HealthStatus>(res);
}

export async function parseResumeFile(
  file: File,
  verifyWithGemini = true
): Promise<ParseResumeResponse> {
  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(
    `${API_BASE_URL}/api/parse-resume?verify_with_gemini=${verifyWithGemini}`,
    {
      method: "POST",
      body: formData,
    }
  );
  return handleResponse<ParseResumeResponse>(res);
}

export async function verifyParsedProfile(
  rawText: string,
  parsedProfile: CandidateProfile,
  forceRefresh = false
): Promise<{ profile: CandidateProfile; verification: ParseVerificationMeta }> {
  const res = await fetch(`${API_BASE_URL}/api/verify-parse`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      raw_text: rawText,
      parsed_profile: parsedProfile,
      force_refresh: forceRefresh,
    }),
  });
  return handleResponse<{
    profile: CandidateProfile;
    verification: ParseVerificationMeta;
  }>(res);
}

export async function analyzeJD(
  jobDescription: string
): Promise<JDAnalysisResponse> {
  const res = await fetch(`${API_BASE_URL}/api/analyze-jd`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ job_description: jobDescription }),
  });
  return handleResponse<JDAnalysisResponse>(res);
}

export async function matchProfileToJD(
  profile: CandidateProfile,
  jobDescription: string
): Promise<MatchGapReport> {
  const res = await fetch(`${API_BASE_URL}/api/match-profile-jd`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      profile,
      job_description: jobDescription,
    }),
  });
  return handleResponse<MatchGapReport>(res);
}

export async function tailorResume(
  request: TailorResumeRequest
): Promise<TailorResumeResponse> {
  const res = await fetch(`${API_BASE_URL}/api/tailor-resume`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });
  return handleResponse<TailorResumeResponse>(res);
}

export async function listSavedProfiles(): Promise<SavedProfileSummary[]> {
  const res = await fetch(`${API_BASE_URL}/api/profiles`, {
    cache: "no-store",
  });
  return handleResponse<SavedProfileSummary[]>(res);
}

export async function saveBaseProfile(
  label: string,
  profile: CandidateProfile,
  profileId?: string
): Promise<SavedProfileRecord> {
  const res = await fetch(`${API_BASE_URL}/api/profiles`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ label, profile, profile_id: profileId }),
  });
  return handleResponse<SavedProfileRecord>(res);
}

export async function getSavedProfile(
  profileId: string
): Promise<SavedProfileRecord> {
  const res = await fetch(`${API_BASE_URL}/api/profiles/${profileId}`, {
    cache: "no-store",
  });
  return handleResponse<SavedProfileRecord>(res);
}

export async function deleteSavedProfile(profileId: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/api/profiles/${profileId}`, {
    method: "DELETE",
  });
  await handleResponse<{ deleted: boolean }>(res);
}

export async function listSavedApplications(): Promise<
  SavedApplicationSummary[]
> {
  const res = await fetch(`${API_BASE_URL}/api/applications`, {
    cache: "no-store",
  });
  return handleResponse<SavedApplicationSummary[]>(res);
}

export async function saveApplication(params: {
  role_title: string;
  company_hint?: string;
  job_description: string;
  base_profile: CandidateProfile;
  tailor_response: TailorResumeResponse;
}): Promise<SavedApplicationRecord> {
  const res = await fetch(`${API_BASE_URL}/api/applications`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  return handleResponse<SavedApplicationRecord>(res);
}

export async function getSavedApplication(
  appId: string
): Promise<SavedApplicationRecord> {
  const res = await fetch(`${API_BASE_URL}/api/applications/${appId}`, {
    cache: "no-store",
  });
  return handleResponse<SavedApplicationRecord>(res);
}

export async function deleteSavedApplication(appId: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/api/applications/${appId}`, {
    method: "DELETE",
  });
  await handleResponse<{ deleted: boolean }>(res);
}

export async function rateResume(params: {
  profile: CandidateProfile;
  job_description?: string;
  include_ai_critique?: boolean;
  force_refresh?: boolean;
}): Promise<RateResumeResponse> {
  const res = await fetch(`${API_BASE_URL}/api/rate-resume`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      profile: params.profile,
      job_description: params.job_description ?? "",
      include_ai_critique: params.include_ai_critique ?? false,
      force_refresh: params.force_refresh ?? false,
    }),
  });
  return handleResponse<RateResumeResponse>(res);
}
