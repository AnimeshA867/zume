"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  Award,
  CheckCircle2,
  Loader2,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Progress } from "@/components/ui/progress";
import { useToast } from "@/hooks/use-toast";
import { rateResume } from "@/lib/api";
import {
  isProfileEmpty,
  type CandidateProfile,
  type RateResumeResponse,
} from "@/lib/types";

interface ResumeRatingDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  profile: CandidateProfile;
  jobDescription: string;
  previewLabel: string;
}

export function ResumeRatingDialog({
  open,
  onOpenChange,
  profile,
  jobDescription,
  previewLabel,
}: ResumeRatingDialogProps) {
  const [report, setReport] = useState<RateResumeResponse | null>(null);
  const [loadingLocal, setLoadingLocal] = useState(false);
  const [loadingAI, setLoadingAI] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const { toast } = useToast();

  const fetchLocalRating = useCallback(async () => {
    if (isProfileEmpty(profile)) {
      setReport(null);
      return;
    }
    setLoadingLocal(true);
    setErrorMsg(null);
    try {
      const res = await rateResume({
        profile,
        job_description: jobDescription,
        include_ai_critique: false,
      });
      setReport(res);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Could not reach rating API."
      );
    } finally {
      setLoadingLocal(false);
    }
  }, [profile, jobDescription]);

  useEffect(() => {
    if (open) {
      void fetchLocalRating();
    }
  }, [open, fetchLocalRating]);

  const handleRunAICritique = async (forceRefresh = false) => {
    if (isProfileEmpty(profile)) return;
    setLoadingAI(true);
    try {
      const res = await rateResume({
        profile,
        job_description: jobDescription,
        include_ai_critique: true,
        force_refresh: forceRefresh,
      });
      setReport(res);
      toast({
        title: res.ai_critique?.cached
          ? "Loaded cached recruiter critique (0 API calls)"
          : "Gemini recruiter critique ready",
        description: `Reviewing ${previewLabel}.`,
      });
    } catch (err) {
      toast({
        title: "Recruiter critique failed",
        description: err instanceof Error ? err.message : "Gemini error.",
        variant: "destructive",
      });
    } finally {
      setLoadingAI(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[88vh] max-w-2xl overflow-y-auto bg-[#FAF8F4]">
        <DialogHeader>
          <DialogTitle className="font-editorial flex items-center gap-2 text-2xl font-medium text-[#1A1916]">
            <Award className="h-5 w-5 text-[#1E4D3B]" />
            Resume Rating &amp; Quality Scorecard
          </DialogTitle>
          <DialogDescription className="text-xs text-[#645E55]">
            Evaluating <strong>{previewLabel}</strong> locally (0 AI calls), with optional cached Gemini recruiter critique.
          </DialogDescription>
        </DialogHeader>

        {isProfileEmpty(profile) ? (
          <div className="rounded-md border border-dashed border-[#D5CEC2] bg-white p-6 text-center text-xs text-[#645E55]">
            Add your resume details or upload a file in Step 01 before rating.
          </div>
        ) : loadingLocal && !report ? (
          <div className="flex items-center justify-center py-10 text-xs text-[#645E55]">
            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            Scoring resume locally...
          </div>
        ) : errorMsg ? (
          <div className="rounded-md border border-[#F3D8B6] bg-[#FDF4E7] p-4 text-xs text-[#92400E]">
            {errorMsg}
          </div>
        ) : report ? (
          <div className="space-y-4">
            {/* Overall Score Header */}
            <div className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-[#E5E0D6] bg-white p-4">
              <div className="min-w-0 flex-1">
                <p className="font-mono-label text-[10px] uppercase tracking-wider text-[#1E4D3B]">
                  Deterministic Rubric Score
                </p>
                <p className="mt-1 text-sm text-[#4C4740]">{report.summary}</p>
              </div>
              <div className="flex items-center gap-3">
                <div className="flex h-12 w-12 items-center justify-center rounded-md border border-[#CBE3D6] bg-[#EBF5F0] font-editorial text-xl font-semibold text-[#1E4D3B]">
                  {report.grade}
                </div>
                <div className="text-right">
                  <div className="font-mono-label text-2xl font-semibold text-[#1A1916]">
                    {Math.round(report.overall_score)}
                    <span className="text-xs font-normal text-[#645E55]">/100</span>
                  </div>
                </div>
              </div>
            </div>

            {/* Category Breakdown */}
            <div className="space-y-2.5 rounded-lg border border-[#E5E0D6] bg-white p-4">
              {report.categories.map((cat) => {
                const pct =
                  cat.max_score > 0
                    ? Math.round((cat.score / cat.max_score) * 100)
                    : 0;
                return (
                  <div key={cat.id} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-medium text-[#1A1916]">
                        {cat.label}
                      </span>
                      <span className="font-mono-label text-[11px] text-[#4C4740]">
                        {cat.score} / {cat.max_score}
                      </span>
                    </div>
                    <Progress value={pct} className="h-1.5 bg-[#EFECE5]" />
                    <p className="text-[11px] text-[#645E55]">{cat.detail}</p>
                  </div>
                );
              })}
            </div>

            {/* Strengths & Improvements */}
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-lg border border-[#CBE3D6] bg-[#EBF5F0]/70 p-3.5">
                <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#1E4D3B]">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Strengths
                </h4>
                {report.strengths.length === 0 ? (
                  <p className="mt-2 text-xs text-[#4C4740]">
                    Populate more sections to surface strengths.
                  </p>
                ) : (
                  <ul className="mt-2 space-y-1 text-xs text-[#2D2A26]">
                    {report.strengths.map((s, idx) => (
                      <li key={idx}>• {s}</li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="rounded-lg border border-[#F3D8B6] bg-[#FDF4E7]/80 p-3.5">
                <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#B45309]">
                  <AlertCircle className="h-3.5 w-3.5" />
                  Improvements
                </h4>
                {report.improvements.length === 0 ? (
                  <p className="mt-2 text-xs text-[#4C4740]">
                    No major structural issues detected.
                  </p>
                ) : (
                  <ul className="mt-2 space-y-1 text-xs text-[#2D2A26]">
                    {report.improvements.map((imp, idx) => (
                      <li key={idx}>• {imp}</li>
                    ))}
                  </ul>
                )}
              </div>
            </div>

            {/* Optional Gemini Recruiter Critique */}
            <div className="rounded-lg border border-[#E5E0D6] bg-white p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-[#1E4D3B]">
                    Optional Gemini Recruiter Critique
                  </h4>
                  <p className="text-[11px] text-[#645E55]">
                    1 cached call · grounded strictly in your real profile.
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  {report.ai_critique && (
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      disabled={loadingAI}
                      onClick={() => void handleRunAICritique(true)}
                      className="h-8 text-xs"
                    >
                      <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
                      Refresh
                    </Button>
                  )}
                  <Button
                    type="button"
                    size="sm"
                    disabled={loadingAI}
                    onClick={() => void handleRunAICritique(false)}
                    className="h-8 bg-[#1E4D3B] text-xs text-white hover:bg-[#173B2D]"
                  >
                    {loadingAI ? (
                      <>
                        <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
                        Reviewing...
                      </>
                    ) : (
                      <>
                        <Sparkles className="mr-1.5 h-3.5 w-3.5" />
                        {report.ai_critique ? "Reload Critique" : "Get Gemini Critique"}
                      </>
                    )}
                  </Button>
                </div>
              </div>

              {report.ai_critique && (
                <div className="mt-3 space-y-2.5 border-t border-[#EEE9DF] pt-3 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <p className="font-medium text-[#1A1916]">
                      {report.ai_critique.verdict}
                    </p>
                    <span className="font-mono-label shrink-0 rounded bg-[#FAF8F4] px-2 py-0.5 text-[10px] text-[#645E55]">
                      {report.ai_critique.cached ? "cached" : report.ai_critique.model_used}
                    </span>
                  </div>
                  {report.ai_critique.top_strengths.length > 0 && (
                    <div>
                      <span className="font-semibold text-[#1E4D3B]">Standouts: </span>
                      <span className="text-[#4C4740]">
                        {report.ai_critique.top_strengths.join(" · ")}
                      </span>
                    </div>
                  )}
                  {report.ai_critique.priority_fixes.length > 0 && (
                    <ul className="space-y-1 text-[#4C4740]">
                      {report.ai_critique.priority_fixes.map((fix, idx) => (
                        <li key={idx}>→ {fix}</li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </div>
          </div>
        ) : null}
      </DialogContent>
    </Dialog>
  );
}
