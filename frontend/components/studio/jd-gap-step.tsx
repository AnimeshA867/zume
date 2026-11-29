"use client";

import React, { useRef } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Loader2,
  Mail,
  Plus,
  Sparkles,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { isProfileEmpty, type CandidateProfile, type MatchGapReport } from "@/lib/types";

interface JDAndGapStepProps {
  profile: CandidateProfile;
  jobDescription: string;
  focusNotes: string;
  matchReport: MatchGapReport | null;
  isMatching: boolean;
  matchError?: string | null;
  lastAnalyzedAt?: string | null;
  isTailoring: boolean;
  onJobDescriptionChange: (value: string) => void;
  onFocusNotesChange: (value: string) => void;
  onRunLocalMatch: () => Promise<boolean>;
  onAddVerifiedSkill: (skill: string) => void;
  onTailorWithGemini: () => void;
  onOpenEmail?: () => void;
}

export function JDAndGapStep({
  profile,
  jobDescription,
  focusNotes,
  matchReport,
  isMatching,
  matchError,
  lastAnalyzedAt,
  isTailoring,
  onJobDescriptionChange,
  onFocusNotesChange,
  onRunLocalMatch,
  onAddVerifiedSkill,
  onTailorWithGemini,
  onOpenEmail,
}: JDAndGapStepProps) {
  const reportRef = useRef<HTMLElement>(null);
  const emptyProfile = isProfileEmpty(profile);
  const canTailor = !emptyProfile && jobDescription.trim().length > 0 && !isTailoring;

  const handleAnalyzeClick = async () => {
    const ok = await onRunLocalMatch();
    if (ok) {
      window.setTimeout(() => {
        reportRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }, 60);
    }
  };

  return (
    <div className="space-y-6">
      {/* Job Description Input */}
      <section className="rounded-lg border border-[#E5E0D6] bg-white p-5">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <p className="font-mono-label text-[11px] uppercase tracking-wider text-[#1E4D3B]">
              02 · Local JD & Gap Engine (0 AI Calls)
            </p>
            <h2 className="font-editorial mt-0.5 text-xl font-medium text-[#1A1916]">
              Paste the target job description
            </h2>
          </div>
          <div className="flex items-center gap-2">
            {lastAnalyzedAt && !isMatching && (
              <span className="font-mono-label hidden text-[10px] text-[#645E55] sm:inline">
                Updated {lastAnalyzedAt}
              </span>
            )}
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={!jobDescription.trim() || isMatching}
              onClick={() => void handleAnalyzeClick()}
            >
              {isMatching ? (
                <>
                  <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
                  Analyzing...
                </>
              ) : (
                "Analyze Locally"
              )}
            </Button>
          </div>
        </div>

        {matchError && (
          <div className="mt-3 rounded-md border border-[#F3D8B6] bg-[#FDF4E7] p-3 text-xs text-[#92400E]">
            {matchError}
          </div>
        )}

        <Textarea
          className="mt-3 min-h-[190px] resize-y text-sm leading-relaxed"
          value={jobDescription}
          onChange={(e) => onJobDescriptionChange(e.target.value)}
          placeholder="Paste the full job description (title, responsibilities, required and preferred qualifications)..."
        />

        <div className="mt-3 space-y-1.5">
          <Label htmlFor="focus-notes" className="text-xs text-[#645E55]">
            Optional Tailoring Emphasis (truthful instructions only, e.g. &quot;Emphasize API latency work&quot;)
          </Label>
          <Input
            id="focus-notes"
            value={focusNotes}
            onChange={(e) => onFocusNotesChange(e.target.value)}
            placeholder="Optional emphasis for Gemini..."
          />
        </div>
      </section>

      {/* Live Local Match & Gap Report */}
      {matchReport ? (
        <section
          ref={reportRef}
          className="rounded-lg border border-[#E5E0D6] bg-white p-5 space-y-5"
        >
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[#EEE9DF] pb-4">
            <div>
              <p className="font-mono-label text-[11px] uppercase tracking-wider text-[#645E55]">
                {matchReport.jd_analysis.role_title || "Target Role Analysis"}
              </p>
              <p className="mt-1 text-sm text-[#4C4740]">{matchReport.summary}</p>
            </div>
            <div className="text-right">
              <div className="font-mono-label text-3xl font-semibold text-[#1E4D3B]">
                {Math.round(matchReport.overall_score)}%
              </div>
              <div className="font-mono-label text-[10px] uppercase tracking-wider text-[#645E55]">
                Baseline Match
              </div>
            </div>
          </div>

          {(matchReport.jd_analysis.contact_emails?.length ?? 0) > 0 && onOpenEmail && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[#CBE3D6] bg-[#EBF5F0]/70 px-3.5 py-2.5 text-xs">
              <div className="flex items-center gap-2 text-[#1E4D3B]">
                <Mail className="h-3.5 w-3.5 shrink-0" />
                <span>
                  Company email detected:{" "}
                  <strong>{matchReport.jd_analysis.contact_emails![0]}</strong>
                </span>
              </div>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={onOpenEmail}
                className="h-7 bg-white text-xs text-[#1E4D3B]"
              >
                Draft Application Email
              </Button>
            </div>
          )}

          {/* Experience & Education Alignment */}
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-md border border-[#E5E0D6] bg-[#FAF8F4] p-3">
              <div className="font-mono-label text-[10px] uppercase tracking-wider text-[#645E55]">
                Experience Alignment
              </div>
              <div className="mt-1 text-sm font-medium text-[#1A1916]">
                {matchReport.estimated_years_experience} yrs estimated
                {matchReport.jd_analysis.min_years_experience !== null
                  ? ` vs ${matchReport.jd_analysis.min_years_experience}+ yrs asked`
                  : " (no minimum stated)"}
              </div>
              <div className="font-mono-label mt-0.5 text-[11px] uppercase text-[#1E4D3B]">
                {matchReport.experience_alignment}
              </div>
            </div>

            <div className="rounded-md border border-[#E5E0D6] bg-[#FAF8F4] p-3">
              <div className="font-mono-label text-[10px] uppercase tracking-wider text-[#645E55]">
                Education Alignment
              </div>
              <div className="mt-1 text-sm font-medium text-[#1A1916]">
                {matchReport.jd_analysis.education_requirement ||
                  "No degree level specified"}
              </div>
              <div className="font-mono-label mt-0.5 text-[11px] uppercase text-[#1E4D3B]">
                {matchReport.education_alignment}
              </div>
            </div>
          </div>

          {/* Verified Matched Skills */}
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#1E4D3B]">
              Verified Matches ({matchReport.matched_required_skills.length} required
              {matchReport.matched_preferred_skills.length > 0
                ? `, ${matchReport.matched_preferred_skills.length} preferred`
                : ""}
              )
            </h3>
            {matchReport.matched_required_skills.length === 0 &&
            matchReport.matched_preferred_skills.length === 0 ? (
              <p className="mt-2 text-xs text-[#645E55]">
                No overlapping skills matched yet.
              </p>
            ) : (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {[
                  ...matchReport.matched_required_skills,
                  ...matchReport.matched_preferred_skills,
                ].map((m) => (
                  <span
                    key={m.skill}
                    title={`Evidence: ${m.evidence_locations.join(", ")}`}
                    className="inline-flex items-center gap-1.5 rounded-full border border-[#CBE3D6] bg-[#EBF5F0] px-2.5 py-1 text-xs font-medium text-[#1E4D3B]"
                  >
                    <CheckCircle2 className="h-3 w-3 shrink-0" />
                    <span>{m.skill}</span>
                    <span className="font-mono-label text-[10px] opacity-75">
                      ({m.evidence_locations[0]})
                    </span>
                  </span>
                ))}
              </div>
            )}
          </div>

          {/* Honest Missing Skill Gaps */}
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#B45309]">
              Honest Gaps — Never Fabricated (
              {matchReport.missing_required_skills.length} required
              {matchReport.missing_preferred_skills.length > 0
                ? `, ${matchReport.missing_preferred_skills.length} preferred`
                : ""}
              )
            </h3>
            <p className="mt-0.5 text-xs text-[#645E55]">
              Zume will not add missing skills automatically. Only click &quot;+ I have this&quot; if you genuinely have experience with it.
            </p>
            {matchReport.missing_required_skills.length === 0 &&
            matchReport.missing_preferred_skills.length === 0 ? (
              <p className="mt-2 text-xs text-[#1E4D3B]">
                No detected skill gaps against this job description.
              </p>
            ) : (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {matchReport.missing_required_skills.map((skill) => (
                  <span
                    key={`req-${skill}`}
                    className="inline-flex items-center gap-1 rounded-full border border-[#F3D8B6] bg-[#FDF4E7] px-2.5 py-1 text-xs font-medium text-[#92400E]"
                  >
                    <AlertCircle className="h-3 w-3 shrink-0" />
                    <span>{skill}</span>
                    <button
                      type="button"
                      onClick={() => onAddVerifiedSkill(skill)}
                      className="ml-1 inline-flex items-center rounded bg-white/80 px-1.5 py-0.5 text-[10px] font-semibold text-[#1E4D3B] hover:bg-white"
                      title={`Add ${skill} to your verified skills`}
                    >
                      <Plus className="mr-0.5 h-2.5 w-2.5" />I have this
                    </button>
                  </span>
                ))}
                {matchReport.missing_preferred_skills.map((skill) => (
                  <span
                    key={`pref-${skill}`}
                    className="inline-flex items-center gap-1 rounded-full border border-[#E5E0D6] bg-[#FAF8F4] px-2.5 py-1 text-xs text-[#645E55]"
                  >
                    <span>{skill} (nice-to-have)</span>
                    <button
                      type="button"
                      onClick={() => onAddVerifiedSkill(skill)}
                      className="ml-1 inline-flex items-center rounded bg-white px-1.5 py-0.5 text-[10px] font-medium text-[#1E4D3B] hover:bg-[#EBF5F0]"
                    >
                      <Plus className="mr-0.5 h-2.5 w-2.5" />I have this
                    </button>
                  </span>
                ))}
              </div>
            )}
          </div>

          {/* ATS Checks */}
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#645E55]">
              ATS Readiness Checks
            </h3>
            <div className="mt-2 space-y-1.5">
              {matchReport.ats_checks.map((check) => (
                <div
                  key={check.id}
                  className="flex items-start gap-2 rounded border border-[#EEE9DF] bg-[#FAF8F4] px-3 py-2 text-xs"
                >
                  {check.passed ? (
                    <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#1E4D3B]" />
                  ) : (
                    <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#B45309]" />
                  )}
                  <div>
                    <span className="font-medium text-[#1A1916]">
                      {check.label}:
                    </span>{" "}
                    <span className="text-[#645E55]">{check.detail}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>
      ) : (
        <div className="rounded-lg border border-dashed border-[#D5CEC2] bg-white/60 p-6 text-center text-sm text-[#645E55]">
          Paste a job description above to see real-time local skill matching, honest gaps, and ATS readiness checks before calling Gemini.
        </div>
      )}

      {/* Single-Call Gemini Action */}
      <div className="rounded-lg border border-[#1E4D3B]/25 bg-[#EBF5F0]/60 p-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="text-sm font-semibold text-[#1A1916]">
              Ready to tailor wording to this role?
            </div>
            <p className="text-xs text-[#4C4740]">
              Uses 1 cached Gemini call to align summary, bullet phrasing, and skill priority using only your verified facts.
            </p>
          </div>
          <Button
            type="button"
            disabled={!canTailor}
            onClick={onTailorWithGemini}
            className="shrink-0 bg-[#1E4D3B] text-white hover:bg-[#173B2D]"
          >
            {isTailoring ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Tailoring...
              </>
            ) : (
              <>
                <Sparkles className="mr-2 h-4 w-4" />
                Tailor with Gemini (1 Call)
              </>
            )}
          </Button>
        </div>
        {emptyProfile && (
          <p className="mt-2 text-xs text-[#92400E]">
            Add your name, experience, or skills in Step 01 before tailoring.
          </p>
        )}
      </div>
    </div>
  );
}
