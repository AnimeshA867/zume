"use client";

import React from "react";
import {
  AlertTriangle,
  ArrowRight,
  Award,
  BookmarkPlus,
  Check,
  Loader2,
  Mail,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import type { CandidateProfile, TailorResumeResponse } from "@/lib/types";

interface TailorReviewStepProps {
  tailorResult: TailorResumeResponse | null;
  isTailoring: boolean;
  isSavingApplication?: boolean;
  onUpdateTailoredProfile: (next: CandidateProfile) => void;
  onRetailorFresh: () => void;
  onAdoptIntoProfile: () => void;
  onSaveApplication: () => void;
  onOpenRating?: () => void;
  onOpenEmail?: () => void;
  onGoToJDStep: () => void;
}

export function TailorReviewStep({
  tailorResult,
  isTailoring,
  isSavingApplication = false,
  onUpdateTailoredProfile,
  onRetailorFresh,
  onAdoptIntoProfile,
  onSaveApplication,
  onOpenRating,
  onOpenEmail,
  onGoToJDStep,
}: TailorReviewStepProps) {
  if (!tailorResult) {
    return (
      <div className="rounded-lg border border-dashed border-[#D5CEC2] bg-white p-8 text-center">
        <p className="font-mono-label text-[11px] uppercase tracking-wider text-[#645E55]">
          03 · Tailored Review
        </p>
        <h2 className="font-editorial mt-2 text-2xl font-medium text-[#1A1916]">
          No tailored draft generated yet
        </h2>
        <p className="mx-auto mt-2 max-w-md text-sm text-[#645E55]">
          Complete your verified profile and paste a target job description in Step 02, then run a single grounded Gemini tailoring call.
        </p>
        <Button
          type="button"
          onClick={onGoToJDStep}
          className="mt-5 bg-[#1E4D3B] text-white hover:bg-[#173B2D]"
        >
          Go to Target Role & Gaps →
        </Button>
      </div>
    );
  }

  const { tailored_profile, verification, before_match, after_match, changes } =
    tailorResult;

  return (
    <div className="space-y-6">
      {/* Grounding Verification Banner */}
      <section
        className={`rounded-lg border p-5 ${
          verification.passed
            ? "border-[#CBE3D6] bg-[#EBF5F0]"
            : "border-[#F3D8B6] bg-[#FDF4E7]"
        }`}
      >
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-start gap-2.5">
            {verification.passed ? (
              <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-[#1E4D3B]" />
            ) : (
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-[#B45309]" />
            )}
            <div>
              <h2 className="text-sm font-semibold text-[#1A1916]">
                {verification.passed
                  ? "Verified Grounded — Zero Fabricated Facts"
                  : "Guardrail Review Flagged Items"}
              </h2>
              <p className="font-mono-label mt-0.5 text-[11px] text-[#4C4740]">
                Model: {tailorResult.model_used} ·{" "}
                {tailorResult.cached
                  ? "Served from cache (0 API calls)"
                  : "Fresh Gemini call (1 API call)"}
              </p>
            </div>
          </div>

          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={isTailoring}
            onClick={onRetailorFresh}
            className="bg-white"
          >
            {isTailoring ? (
              <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
            ) : (
              <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
            )}
            Re-tailor (Fresh)
          </Button>
        </div>

        {verification.blocked_additions.length > 0 && (
          <p className="mt-3 text-xs text-[#92400E]">
            <strong>Blocked unverified skills:</strong>{" "}
            {verification.blocked_additions.join(", ")}
          </p>
        )}

        {verification.warnings.length > 0 && (
          <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-[#92400E]">
            {verification.warnings.map((w, idx) => (
              <li key={idx}>{w}</li>
            ))}
          </ul>
        )}
      </section>

      {/* Score Delta & Remaining Gaps */}
      <section className="rounded-lg border border-[#E5E0D6] bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <div>
              <div className="font-mono-label text-[10px] uppercase tracking-wider text-[#645E55]">
                Original Match
              </div>
              <div className="font-mono-label text-2xl font-medium text-[#645E55]">
                {Math.round(before_match.overall_score)}%
              </div>
            </div>
            <ArrowRight className="h-4 w-4 text-[#645E55]" />
            <div>
              <div className="font-mono-label text-[10px] uppercase tracking-wider text-[#1E4D3B]">
                Tailored Match
              </div>
              <div className="font-mono-label text-2xl font-semibold text-[#1E4D3B]">
                {Math.round(after_match.overall_score)}%
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {onOpenRating && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={onOpenRating}
              >
                <Award className="mr-1.5 h-3.5 w-3.5 text-[#1E4D3B]" />
                Rate Draft
              </Button>
            )}
            {onOpenEmail && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={onOpenEmail}
              >
                <Mail className="mr-1.5 h-3.5 w-3.5 text-[#1E4D3B]" />
                Send Email
              </Button>
            )}
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={isSavingApplication}
              onClick={onSaveApplication}
            >
              {isSavingApplication ? (
                <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
              ) : (
                <BookmarkPlus className="mr-1.5 h-3.5 w-3.5 text-[#1E4D3B]" />
              )}
              Save to History
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={onAdoptIntoProfile}
            >
              <Check className="mr-1.5 h-3.5 w-3.5 text-[#1E4D3B]" />
              Adopt Tailored Text into Base Profile
            </Button>
          </div>
        </div>

        {after_match.missing_required_skills.length > 0 && (
          <p className="mt-3 border-t border-[#EEE9DF] pt-3 text-xs text-[#645E55]">
            <span className="font-semibold text-[#B45309]">
              Remaining honest gaps:
            </span>{" "}
            {after_match.missing_required_skills.join(", ")}
          </p>
        )}
      </section>

      {/* Direct Fine-Tuning of Tailored Summary & Bullets */}
      <section className="rounded-lg border border-[#E5E0D6] bg-white p-5 space-y-4">
        <div>
          <h3 className="font-editorial text-lg font-medium text-[#1A1916]">
            Refine Tailored Copy
          </h3>
          <p className="text-xs text-[#645E55]">
            Edits here update your Tailored Resume sheet live for PDF export.
          </p>
        </div>

        <div className="space-y-1.5">
          <label className="text-xs font-medium text-[#645E55]">
            Tailored Summary
          </label>
          <Textarea
            rows={3}
            value={tailored_profile.summary}
            onChange={(e) =>
              onUpdateTailoredProfile({
                ...tailored_profile,
                summary: e.target.value,
              })
            }
          />
        </div>

        {tailored_profile.experience.map((exp, expIdx) => (
          <div
            key={exp.id || expIdx}
            className="rounded-md border border-[#E5E0D6] bg-[#FAF8F4] p-3.5 space-y-2"
          >
            <div className="text-xs font-semibold text-[#1A1916]">
              {exp.position} · {exp.company}
            </div>
            {exp.bullets.map((bullet, bIdx) => (
              <Textarea
                key={bIdx}
                rows={2}
                className="min-h-[40px] bg-white text-sm"
                value={bullet}
                onChange={(e) => {
                  const nextExp = tailored_profile.experience.map((item, i) =>
                    i === expIdx
                      ? {
                          ...item,
                          bullets: item.bullets.map((b, j) =>
                            j === bIdx ? e.target.value : b
                          ),
                        }
                      : item
                  );
                  onUpdateTailoredProfile({
                    ...tailored_profile,
                    experience: nextExp,
                  });
                }}
              />
            ))}
          </div>
        ))}
      </section>

      {/* Transparent Change Log */}
      <section className="rounded-lg border border-[#E5E0D6] bg-white p-5">
        <h3 className="font-editorial text-lg font-medium text-[#1A1916]">
          Transparent Change Rationale ({changes.length})
        </h3>
        {changes.length === 0 ? (
          <p className="mt-2 text-xs text-[#645E55]">
            No wording changes were returned; your original phrasing was preserved.
          </p>
        ) : (
          <div className="mt-3 space-y-3">
            {changes.map((chg, idx) => (
              <div
                key={idx}
                className="rounded-md border border-[#E5E0D6] bg-[#FAF8F4] p-3.5 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono-label rounded bg-white px-2 py-0.5 text-[10px] uppercase tracking-wider text-[#1E4D3B]">
                    {chg.section}
                    {chg.entry_id ? ` · ${chg.entry_id}` : ""}
                  </span>
                </div>
                <p className="mt-2 font-medium text-[#1A1916]">{chg.reason}</p>
                {chg.before && (
                  <p className="mt-1.5 text-[#645E55] line-through">
                    {chg.before}
                  </p>
                )}
                {chg.after && (
                  <p className="mt-1 text-[#1E4D3B]">{chg.after}</p>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
