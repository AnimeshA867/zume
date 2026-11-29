"use client";

import React, { useEffect, useState } from "react";
import {
  FileDown,
  RotateCcw,
  Sparkles,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { useToast } from "@/hooks/use-toast";
import {
  checkHealth,
  matchProfileToJD,
  tailorResume,
  type HealthStatus,
} from "@/lib/api";
import { EMPTY_PROFILE, SAMPLE_JD, SAMPLE_PROFILE } from "@/lib/samples";
import {
  isProfileEmpty,
  type CandidateProfile,
  type MatchGapReport,
  type ParseResumeResponse,
  type StudioStep,
  type TailorResumeResponse,
  type TemplateId,
} from "@/lib/types";
import { JDAndGapStep } from "./jd-gap-step";
import { ProfileStep } from "./profile-step";
import { ResumeSheet } from "./resume-sheet";
import { TailorReviewStep } from "./tailor-review-step";

const STORAGE_KEY = "zume-studio-v2";

interface PersistedStudioState {
  profile: CandidateProfile;
  jobDescription: string;
  focusNotes: string;
  templateId: TemplateId;
  tailorResult: TailorResumeResponse | null;
  previewMode: "original" | "tailored";
}

export function StudioWorkspace() {
  const [hydrated, setHydrated] = useState(false);
  const [step, setStep] = useState<StudioStep>("profile");
  const [mobilePane, setMobilePane] = useState<"workbench" | "preview">(
    "workbench"
  );

  const [profile, setProfile] = useState<CandidateProfile>(EMPTY_PROFILE);
  const [parseMeta, setParseMeta] = useState<Pick<
    ParseResumeResponse,
    "raw_text" | "source_format" | "confidence_score" | "warnings"
  > | null>(null);
  const [jobDescription, setJobDescription] = useState("");
  const [focusNotes, setFocusNotes] = useState("");
  const [templateId, setTemplateId] = useState<TemplateId>("editorial");
  const [matchReport, setMatchReport] = useState<MatchGapReport | null>(null);
  const [tailorResult, setTailorResult] = useState<TailorResumeResponse | null>(
    null
  );
  const [previewMode, setPreviewMode] = useState<"original" | "tailored">(
    "original"
  );

  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [healthError, setHealthError] = useState(false);
  const [isMatching, setIsMatching] = useState(false);
  const [isTailoring, setIsTailoring] = useState(false);
  const { toast } = useToast();

  // Hydrate client state safely after mount
  useEffect(() => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as Partial<PersistedStudioState>;
        if (parsed.profile) setProfile(parsed.profile);
        if (typeof parsed.jobDescription === "string")
          setJobDescription(parsed.jobDescription);
        if (typeof parsed.focusNotes === "string")
          setFocusNotes(parsed.focusNotes);
        if (
          parsed.templateId === "editorial" ||
          parsed.templateId === "executive" ||
          parsed.templateId === "minimal"
        ) {
          setTemplateId(parsed.templateId);
        }
        if (parsed.tailorResult) {
          setTailorResult(parsed.tailorResult);
          setPreviewMode(parsed.previewMode || "tailored");
        }
      }
    } catch {
      // Ignore corrupt localStorage payload
    } finally {
      setHydrated(true);
    }
  }, []);

  // Persist changes to localStorage after hydration
  useEffect(() => {
    if (!hydrated) return;
    const payload: PersistedStudioState = {
      profile,
      jobDescription,
      focusNotes,
      templateId,
      tailorResult,
      previewMode,
    };
    localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
  }, [
    hydrated,
    profile,
    jobDescription,
    focusNotes,
    templateId,
    tailorResult,
    previewMode,
  ]);

  // Check backend health once on mount
  useEffect(() => {
    let active = true;
    checkHealth()
      .then((res) => {
        if (active) {
          setHealth(res);
          setHealthError(false);
        }
      })
      .catch(() => {
        if (active) setHealthError(true);
      });
    return () => {
      active = false;
    };
  }, []);

  // Live debounced local Match & Gap evaluation (0 Gemini calls)
  useEffect(() => {
    if (!hydrated) return;
    const trimmed = jobDescription.trim();
    if (!trimmed) {
      setMatchReport(null);
      return;
    }
    const timer = window.setTimeout(async () => {
      setIsMatching(true);
      try {
        const report = await matchProfileToJD(profile, trimmed);
        setMatchReport(report);
      } catch {
        // Silent fallback if backend is offline while typing
      } finally {
        setIsMatching(false);
      }
    }, 450);

    return () => window.clearTimeout(timer);
  }, [hydrated, profile, jobDescription]);

  const handleRunLocalMatch = async () => {
    if (!jobDescription.trim()) return;
    setIsMatching(true);
    try {
      const report = await matchProfileToJD(profile, jobDescription);
      setMatchReport(report);
    } catch (err) {
      toast({
        title: "Backend unreachable",
        description:
          err instanceof Error
            ? err.message
            : "Start the FastAPI server on port 8000.",
        variant: "destructive",
      });
    } finally {
      setIsMatching(false);
    }
  };

  const handleTailor = async (forceRefresh = false) => {
    if (isProfileEmpty(profile) || !jobDescription.trim()) return;
    setIsTailoring(true);
    try {
      const res = await tailorResume({
        profile,
        job_description: jobDescription,
        focus_notes: focusNotes,
        force_refresh: forceRefresh,
      });
      setTailorResult(res);
      setPreviewMode("tailored");
      setStep("tailor");
      toast({
        title: res.cached
          ? "Loaded cached tailored draft (0 API calls)"
          : "Tailored resume ready",
        description: res.verification.passed
          ? "All changes verified against your original profile."
          : "Draft generated with guardrail warnings to review.",
      });
    } catch (err) {
      toast({
        title: "Tailoring failed",
        description:
          err instanceof Error ? err.message : "Could not tailor resume.",
        variant: "destructive",
      });
    } finally {
      setIsTailoring(false);
    }
  };

  const handleAddVerifiedSkill = (skill: string) => {
    if (profile.skills.some((s) => s.toLowerCase() === skill.toLowerCase())) {
      return;
    }
    setProfile({ ...profile, skills: [...profile.skills, skill] });
    toast({
      title: "Skill added",
      description: `${skill} added to your verified skills.`,
    });
  };

  const handleLoadSample = () => {
    setProfile(SAMPLE_PROFILE);
    setJobDescription(SAMPLE_JD);
    setParseMeta(null);
    setTailorResult(null);
    setPreviewMode("original");
    toast({
      title: "Sample loaded",
      description: "Loaded Maya Lin sample profile and backend JD.",
    });
  };

  const handleReset = () => {
    setProfile(EMPTY_PROFILE);
    setParseMeta(null);
    setJobDescription("");
    setFocusNotes("");
    setMatchReport(null);
    setTailorResult(null);
    setPreviewMode("original");
    setStep("profile");
  };

  const activePreviewProfile =
    previewMode === "tailored" && tailorResult
      ? tailorResult.tailored_profile
      : profile;

  return (
    <div className="min-h-screen bg-[#F7F5F0] text-[#1A1916]">
      {/* Compact Editorial Studio Header */}
      <header className="no-print sticky top-0 z-40 border-b border-[#E5E0D6] bg-[#F7F5F0]/95 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-[1600px] items-center justify-between gap-3 px-4 lg:px-6">
          <div className="flex items-center gap-4">
            <div className="flex items-baseline gap-2">
              <span className="font-editorial text-2xl font-semibold tracking-tight text-[#1A1916]">
                Zume
              </span>
              <span className="font-mono-label hidden text-[10px] uppercase tracking-widest text-[#645E55] sm:inline">
                Atelier
              </span>
            </div>

            {/* 3-Step Switcher */}
            <nav className="hidden items-center gap-1 rounded-md border border-[#E5E0D6] bg-white p-0.5 md:flex">
              {[
                { id: "profile" as const, num: "01", label: "Profile" },
                { id: "jd" as const, num: "02", label: "Role & Gaps" },
                { id: "tailor" as const, num: "03", label: "Tailored" },
              ].map((tab) => {
                const active = step === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setStep(tab.id)}
                    className={`flex items-center gap-1.5 rounded px-2.5 py-1 text-xs font-medium transition-colors ${
                      active
                        ? "bg-[#1E4D3B] text-white"
                        : "text-[#645E55] hover:text-[#1A1916]"
                    }`}
                  >
                    <span className="font-mono-label text-[10px] opacity-80">
                      {tab.num}
                    </span>
                    <span>{tab.label}</span>
                  </button>
                );
              })}
            </nav>
          </div>

          <div className="flex items-center gap-2">
            {/* Live Backend Status */}
            <span
              className={`font-mono-label hidden items-center gap-1.5 rounded border px-2 py-1 text-[10px] lg:inline-flex ${
                healthError
                  ? "border-[#F3D8B6] bg-[#FDF4E7] text-[#92400E]"
                  : health
                  ? "border-[#CBE3D6] bg-[#EBF5F0] text-[#1E4D3B]"
                  : "border-[#E5E0D6] bg-white text-[#645E55]"
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  healthError
                    ? "bg-[#B45309]"
                    : health
                    ? "bg-[#1E4D3B]"
                    : "bg-[#9CA3AF]"
                }`}
              />
              {healthError
                ? "API Offline"
                : health
                ? health.gemini_configured
                  ? "API + Gemini Ready"
                  : "Local API Ready"
                : "Checking API..."}
            </span>

            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={handleLoadSample}
              className="hidden h-8 text-xs text-[#4C4740] sm:inline-flex"
            >
              <Sparkles className="mr-1.5 h-3.5 w-3.5 text-[#1E4D3B]" />
              Sample
            </Button>

            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={handleReset}
              className="h-8 px-2 text-xs text-[#645E55]"
              title="Reset studio"
            >
              <RotateCcw className="h-3.5 w-3.5" />
            </Button>

            {/* Template Switcher */}
            <div className="hidden items-center rounded border border-[#E5E0D6] bg-white p-0.5 sm:flex">
              {(["editorial", "executive", "minimal"] as TemplateId[]).map(
                (tpl) => (
                  <button
                    key={tpl}
                    type="button"
                    onClick={() => setTemplateId(tpl)}
                    className={`rounded px-2 py-1 text-[11px] font-medium capitalize transition-colors ${
                      templateId === tpl
                        ? "bg-[#1A1916] text-white"
                        : "text-[#645E55] hover:text-[#1A1916]"
                    }`}
                  >
                    {tpl}
                  </button>
                )
              )}
            </div>

            <Button
              type="button"
              size="sm"
              onClick={() => window.print()}
              disabled={isProfileEmpty(activePreviewProfile)}
              className="h-8 bg-[#1E4D3B] text-xs text-white hover:bg-[#173B2D]"
            >
              <FileDown className="mr-1.5 h-3.5 w-3.5" />
              Export PDF
            </Button>
          </div>
        </div>

        {/* Mobile Step & Pane Bar */}
        <div className="flex items-center justify-between border-t border-[#E5E0D6] bg-white px-4 py-1.5 md:hidden">
          <div className="flex gap-1">
            {[
              { id: "profile" as const, label: "01 Profile" },
              { id: "jd" as const, label: "02 Gaps" },
              { id: "tailor" as const, label: "03 Tailor" },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => {
                  setStep(tab.id);
                  setMobilePane("workbench");
                }}
                className={`rounded px-2 py-1 text-xs font-medium ${
                  step === tab.id
                    ? "bg-[#1E4D3B] text-white"
                    : "text-[#645E55]"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
          <button
            type="button"
            onClick={() =>
              setMobilePane((p) => (p === "workbench" ? "preview" : "workbench"))
            }
            className="font-mono-label rounded border border-[#E5E0D6] px-2 py-1 text-[11px] text-[#1A1916]"
          >
            {mobilePane === "workbench" ? "View Paper →" : "← Edit"}
          </button>
        </div>
      </header>

      {/* Split-Studio Main Workspace */}
      <main className="mx-auto grid max-w-[1600px] grid-cols-1 gap-6 px-4 py-6 lg:grid-cols-12 lg:px-6">
        {/* Left Workbench */}
        <div
          className={`no-print lg:col-span-6 xl:col-span-5 ${
            mobilePane === "preview" ? "hidden md:block" : "block"
          }`}
        >
          {step === "profile" && (
            <ProfileStep
              profile={profile}
              parseMeta={parseMeta}
              onChange={(next) => {
                setProfile(next);
                if (previewMode === "tailored") setPreviewMode("original");
              }}
              onParsed={(parsed) => {
                setProfile(parsed.profile);
                setParseMeta({
                  raw_text: parsed.raw_text,
                  source_format: parsed.source_format,
                  confidence_score: parsed.confidence_score,
                  warnings: parsed.warnings,
                });
                setTailorResult(null);
                setPreviewMode("original");
              }}
              onContinueToJD={() => setStep("jd")}
            />
          )}

          {step === "jd" && (
            <JDAndGapStep
              profile={profile}
              jobDescription={jobDescription}
              focusNotes={focusNotes}
              matchReport={matchReport}
              isMatching={isMatching}
              isTailoring={isTailoring}
              onJobDescriptionChange={setJobDescription}
              onFocusNotesChange={setFocusNotes}
              onRunLocalMatch={handleRunLocalMatch}
              onAddVerifiedSkill={handleAddVerifiedSkill}
              onTailorWithGemini={() => void handleTailor(false)}
            />
          )}

          {step === "tailor" && (
            <TailorReviewStep
              tailorResult={tailorResult}
              isTailoring={isTailoring}
              onUpdateTailoredProfile={(next) => {
                if (!tailorResult) return;
                setTailorResult({ ...tailorResult, tailored_profile: next });
              }}
              onRetailorFresh={() => void handleTailor(true)}
              onAdoptIntoProfile={() => {
                if (!tailorResult) return;
                setProfile(tailorResult.tailored_profile);
                toast({
                  title: "Base profile updated",
                  description: "Tailored summary, bullets, and skills saved into your base profile.",
                });
              }}
              onGoToJDStep={() => setStep("jd")}
            />
          )}
        </div>

        {/* Right Live Paper Canvas */}
        <div
          className={`print-only-container lg:col-span-6 xl:col-span-7 ${
            mobilePane === "workbench" ? "hidden lg:block" : "block"
          }`}
        >
          <div className="lg:sticky lg:top-20">
            {tailorResult && (
              <div className="no-print mb-3 flex items-center justify-between rounded-md border border-[#E5E0D6] bg-white px-3 py-2">
                <span className="text-xs font-medium text-[#4C4740]">
                  Previewing{" "}
                  <strong className="text-[#1A1916]">
                    {previewMode === "tailored"
                      ? "Tailored Draft"
                      : "Original Profile"}
                  </strong>
                </span>
                <div className="flex rounded border border-[#E5E0D6] bg-[#FAF8F4] p-0.5">
                  <button
                    type="button"
                    onClick={() => setPreviewMode("original")}
                    className={`rounded px-2.5 py-1 text-xs font-medium ${
                      previewMode === "original"
                        ? "bg-white text-[#1A1916] shadow-sm"
                        : "text-[#645E55]"
                    }`}
                  >
                    Original
                  </button>
                  <button
                    type="button"
                    onClick={() => setPreviewMode("tailored")}
                    className={`rounded px-2.5 py-1 text-xs font-medium ${
                      previewMode === "tailored"
                        ? "bg-[#1E4D3B] text-white"
                        : "text-[#645E55]"
                    }`}
                  >
                    Tailored
                  </button>
                </div>
              </div>
            )}

            <ResumeSheet
              profile={activePreviewProfile}
              templateId={templateId}
              badgeLabel={
                tailorResult
                  ? `${templateId} · ${
                      previewMode === "tailored" ? "tailored" : "original"
                    }`
                  : `${templateId} template`
              }
            />
          </div>
        </div>
      </main>
    </div>
  );
}
