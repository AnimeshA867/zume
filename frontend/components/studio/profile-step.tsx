"use client";

import React, { useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  ChevronDown,
  ChevronUp,
  FileUp,
  Loader2,
  Plus,
  RefreshCw,
  ShieldCheck,
  Trash2,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { parseResumeFile, verifyParsedProfile } from "@/lib/api";
import { useToast } from "@/hooks/use-toast";
import type {
  CandidateProfile,
  CertificationEntry,
  EducationEntry,
  ExperienceEntry,
  ParseResumeResponse,
  PersonalInfo,
  ProjectEntry,
} from "@/lib/types";

interface ProfileStepProps {
  profile: CandidateProfile;
  parseMeta: Pick<
    ParseResumeResponse,
    "raw_text" | "source_format" | "confidence_score" | "warnings" | "ai_verification"
  > | null;
  onChange: (next: CandidateProfile) => void;
  onParsed: (result: ParseResumeResponse) => void;
  onVerified: (
    nextProfile: CandidateProfile,
    verification: NonNullable<ParseResumeResponse["ai_verification"]>
  ) => void;
  onContinueToJD: () => void;
}

export function ProfileStep({
  profile,
  parseMeta,
  onChange,
  onParsed,
  onVerified,
  onContinueToJD,
}: ProfileStepProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isParsing, setIsParsing] = useState(false);
  const [isVerifying, setIsVerifying] = useState(false);
  const [verifyWithGemini, setVerifyWithGemini] = useState(true);
  const [showRawText, setShowRawText] = useState(false);
  const [skillInput, setSkillInput] = useState("");
  const [langInput, setLangInput] = useState("");
  const { toast } = useToast();

  const updatePersonal = (field: keyof PersonalInfo, value: string) => {
    onChange({
      ...profile,
      personal: { ...profile.personal, [field]: value },
    });
  };

  const handleFile = async (file: File) => {
    setIsParsing(true);
    try {
      const result = await parseResumeFile(file, verifyWithGemini);
      onParsed(result);
      const aiStatus = result.ai_verification?.status;
      toast({
        title:
          aiStatus === "corrected"
            ? "Parsed & auto-corrected by Gemini"
            : aiStatus === "verified"
            ? "Parsed & verified accurate by Gemini"
            : "Resume parsed locally",
        description:
          aiStatus === "corrected"
            ? `Fixed ${result.ai_verification?.issues_found.length || 1} extraction issue(s) against your raw text.`
            : `Extracted ${result.source_format.toUpperCase()} content (${Math.round(
                result.confidence_score
              )}% profile completeness).`,
      });
    } catch (err) {
      toast({
        title: "Could not parse resume",
        description: err instanceof Error ? err.message : "Upload failed.",
        variant: "destructive",
      });
    } finally {
      setIsParsing(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleReverify = async () => {
    if (!parseMeta?.raw_text) return;
    setIsVerifying(true);
    try {
      const res = await verifyParsedProfile(parseMeta.raw_text, profile, true);
      onVerified(res.profile, res.verification);
      toast({
        title:
          res.verification.status === "corrected"
            ? "Profile auto-corrected by Gemini"
            : "Profile verified accurate",
        description:
          res.verification.issues_found[0] ||
          "All parsed fields match the extracted resume text.",
      });
    } catch (err) {
      toast({
        title: "Verification failed",
        description: err instanceof Error ? err.message : "Gemini check failed.",
        variant: "destructive",
      });
    } finally {
      setIsVerifying(false);
    }
  };

  // Experience helpers
  const addExperience = () => {
    const next: ExperienceEntry = {
      id: `exp-${Date.now()}`,
      position: "",
      company: "",
      location: "",
      duration: "",
      bullets: [""],
    };
    onChange({ ...profile, experience: [...profile.experience, next] });
  };

  const updateExperience = (idx: number, patch: Partial<ExperienceEntry>) => {
    const next = profile.experience.map((item, i) =>
      i === idx ? { ...item, ...patch } : item
    );
    onChange({ ...profile, experience: next });
  };

  const moveExperience = (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= profile.experience.length) return;
    const next = [...profile.experience];
    const [moved] = next.splice(idx, 1);
    next.splice(target, 0, moved);
    onChange({ ...profile, experience: next });
  };

  const removeExperience = (idx: number) => {
    onChange({
      ...profile,
      experience: profile.experience.filter((_, i) => i !== idx),
    });
  };

  // Education helpers
  const addEducation = () => {
    const next: EducationEntry = {
      id: `edu-${Date.now()}`,
      institution: "",
      degree: "",
      field: "",
      duration: "",
      gpa: "",
      highlights: [],
    };
    onChange({ ...profile, education: [...profile.education, next] });
  };

  const updateEducation = (idx: number, patch: Partial<EducationEntry>) => {
    const next = profile.education.map((item, i) =>
      i === idx ? { ...item, ...patch } : item
    );
    onChange({ ...profile, education: next });
  };

  const removeEducation = (idx: number) => {
    onChange({
      ...profile,
      education: profile.education.filter((_, i) => i !== idx),
    });
  };

  // Project helpers
  const addProject = () => {
    const next: ProjectEntry = {
      id: `proj-${Date.now()}`,
      name: "",
      role: "",
      duration: "",
      url: "",
      technologies: [],
      bullets: [""],
    };
    onChange({ ...profile, projects: [...profile.projects, next] });
  };

  const updateProject = (idx: number, patch: Partial<ProjectEntry>) => {
    const next = profile.projects.map((item, i) =>
      i === idx ? { ...item, ...patch } : item
    );
    onChange({ ...profile, projects: next });
  };

  const removeProject = (idx: number) => {
    onChange({
      ...profile,
      projects: profile.projects.filter((_, i) => i !== idx),
    });
  };

  // Skills & Languages
  const commitSkills = (raw: string) => {
    const parts = raw
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    if (parts.length === 0) return;
    const existing = new Set(profile.skills.map((s) => s.toLowerCase()));
    const additions = parts.filter((s) => !existing.has(s.toLowerCase()));
    if (additions.length > 0) {
      onChange({ ...profile, skills: [...profile.skills, ...additions] });
    }
    setSkillInput("");
  };

  const commitLanguage = (raw: string) => {
    const val = raw.trim();
    if (!val) return;
    if (!profile.languages.some((l) => l.toLowerCase() === val.toLowerCase())) {
      onChange({ ...profile, languages: [...profile.languages, val] });
    }
    setLangInput("");
  };

  const addCertification = () => {
    const next: CertificationEntry = { name: "", issuer: "", date: "", url: "" };
    onChange({ ...profile, certifications: [...profile.certifications, next] });
  };

  return (
    <div className="space-y-6">
      {/* Local Resume Upload Zone */}
      <section className="rounded-lg border border-[#E5E0D6] bg-white p-5">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <p className="font-mono-label text-[11px] uppercase tracking-wider text-[#1E4D3B]">
              01 · Source Material (0 AI Calls)
            </p>
            <h2 className="font-editorial mt-0.5 text-xl font-medium text-[#1A1916]">
              Import existing resume or enter manually
            </h2>
          </div>
          {parseMeta && (
            <span className="font-mono-label rounded bg-[#EBF5F0] px-2.5 py-1 text-[11px] text-[#1E4D3B]">
              {parseMeta.source_format.toUpperCase()} ·{" "}
              {Math.round(parseMeta.confidence_score)}% parsed
            </span>
          )}
        </div>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setIsDragging(false);
            const dropped = e.dataTransfer.files?.[0];
            if (dropped) void handleFile(dropped);
          }}
          onClick={() => fileInputRef.current?.click()}
          className={`mt-4 flex cursor-pointer flex-col items-center justify-center rounded-md border border-dashed px-4 py-6 text-center transition-colors ${
            isDragging
              ? "border-[#1E4D3B] bg-[#EBF5F0]/60"
              : "border-[#D5CEC2] bg-[#FAF8F4] hover:border-[#1E4D3B]/60"
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.docx,.txt"
            className="hidden"
            onChange={(e) => {
              const chosen = e.target.files?.[0];
              if (chosen) void handleFile(chosen);
            }}
          />
          {isParsing ? (
            <div className="flex items-center gap-2 text-sm text-[#1E4D3B]">
              <Loader2 className="h-4 w-4 animate-spin" />
              {verifyWithGemini
                ? "Parsing locally & verifying with Gemini..."
                : "Parsing locally with zero AI usage..."}
            </div>
          ) : (
            <>
              <FileUp className="h-5 w-5 text-[#1E4D3B]" />
              <p className="mt-2 text-sm font-medium text-[#1A1916]">
                Drop PDF, DOCX, or TXT here, or click to browse
              </p>
              <p className="mt-1 text-xs text-[#645E55]">
                Parsed strictly verbatim — missing fields stay empty.
              </p>
            </>
          )}
        </div>

        <label className="mt-3 flex cursor-pointer items-center gap-2 text-xs text-[#4C4740]">
          <input
            type="checkbox"
            checked={verifyWithGemini}
            onChange={(e) => setVerifyWithGemini(e.target.checked)}
            className="h-3.5 w-3.5 rounded border-[#D5CEC2] accent-[#1E4D3B]"
          />
          <span>
            Verify &amp; auto-correct extraction with Gemini (1 cached call, strict non-fabrication)
          </span>
        </label>

        {parseMeta?.ai_verification && (
          <div
            className={`mt-3 rounded-md border p-3 text-xs ${
              parseMeta.ai_verification.status === "verified" ||
              parseMeta.ai_verification.status === "corrected"
                ? "border-[#CBE3D6] bg-[#EBF5F0] text-[#1E4D3B]"
                : "border-[#F3D8B6] bg-[#FDF4E7] text-[#92400E]"
            }`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-1.5 font-medium">
                <ShieldCheck className="h-3.5 w-3.5 shrink-0" />
                <span>
                  {parseMeta.ai_verification.status === "verified"
                    ? "Verified accurate by Gemini"
                    : parseMeta.ai_verification.status === "corrected"
                    ? `Auto-corrected by Gemini (${parseMeta.ai_verification.issues_found.length} fix(es))`
                    : "Local parse kept"}
                </span>
                {parseMeta.ai_verification.cached && (
                  <span className="font-mono-label rounded bg-white/80 px-1.5 py-0.5 text-[10px]">
                    cached
                  </span>
                )}
              </div>
              {parseMeta.raw_text && (
                <button
                  type="button"
                  disabled={isVerifying}
                  onClick={() => void handleReverify()}
                  className="inline-flex items-center gap-1 rounded bg-white/80 px-2 py-0.5 text-[11px] font-medium hover:bg-white disabled:opacity-60"
                >
                  {isVerifying ? (
                    <Loader2 className="h-3 w-3 animate-spin" />
                  ) : (
                    <RefreshCw className="h-3 w-3" />
                  )}
                  Re-verify
                </button>
              )}
            </div>
            {parseMeta.ai_verification.issues_found.length > 0 && (
              <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-[11px]">
                {parseMeta.ai_verification.issues_found.map((issue, idx) => (
                  <li key={idx}>{issue}</li>
                ))}
              </ul>
            )}
          </div>
        )}

        {parseMeta && parseMeta.warnings.length > 0 && (
          <div className="mt-3 rounded-md border border-[#F3D8B6] bg-[#FDF4E7] p-3 text-xs text-[#92400E]">
            {parseMeta.warnings.map((w, idx) => (
              <div key={idx} className="flex items-start gap-2">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                <span>{w}</span>
              </div>
            ))}
          </div>
        )}

        {parseMeta && parseMeta.raw_text && (
          <div className="mt-3 border-t border-[#EEE9DF] pt-2.5">
            <button
              type="button"
              onClick={() => setShowRawText((v) => !v)}
              className="flex items-center gap-1.5 text-xs font-medium text-[#645E55] hover:text-[#1A1916]"
            >
              {showRawText ? (
                <ChevronUp className="h-3.5 w-3.5" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5" />
              )}
              {showRawText ? "Hide raw extracted text" : "Inspect raw extracted text"}
            </button>
            {showRawText && (
              <pre className="font-mono-label mt-2 max-h-48 overflow-auto whitespace-pre-wrap rounded border border-[#E5E0D6] bg-[#FAF8F4] p-3 text-[11px] leading-relaxed text-[#4C4740]">
                {parseMeta.raw_text}
              </pre>
            )}
          </div>
        )}
      </section>

      {/* Personal Information */}
      <section className="rounded-lg border border-[#E5E0D6] bg-white p-5">
        <h3 className="font-editorial text-lg font-medium text-[#1A1916]">
          Identity & Contact
        </h3>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <div className="space-y-1">
            <Label htmlFor="p-name" className="text-xs text-[#645E55]">
              Full Name
            </Label>
            <Input
              id="p-name"
              value={profile.personal.name}
              onChange={(e) => updatePersonal("name", e.target.value)}
              placeholder="e.g. Maya Lin"
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="p-headline" className="text-xs text-[#645E55]">
              Headline / Current Title
            </Label>
            <Input
              id="p-headline"
              value={profile.personal.headline}
              onChange={(e) => updatePersonal("headline", e.target.value)}
              placeholder="e.g. Backend Software Engineer"
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="p-email" className="text-xs text-[#645E55]">
              Email
            </Label>
            <Input
              id="p-email"
              type="email"
              value={profile.personal.email}
              onChange={(e) => updatePersonal("email", e.target.value)}
              placeholder="you@example.com"
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="p-phone" className="text-xs text-[#645E55]">
              Phone
            </Label>
            <Input
              id="p-phone"
              value={profile.personal.phone}
              onChange={(e) => updatePersonal("phone", e.target.value)}
              placeholder="(555) 123-4567"
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="p-location" className="text-xs text-[#645E55]">
              Location
            </Label>
            <Input
              id="p-location"
              value={profile.personal.location}
              onChange={(e) => updatePersonal("location", e.target.value)}
              placeholder="City, State or Remote"
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="p-linkedin" className="text-xs text-[#645E55]">
              LinkedIn
            </Label>
            <Input
              id="p-linkedin"
              value={profile.personal.linkedin}
              onChange={(e) => updatePersonal("linkedin", e.target.value)}
              placeholder="linkedin.com/in/username"
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="p-github" className="text-xs text-[#645E55]">
              GitHub
            </Label>
            <Input
              id="p-github"
              value={profile.personal.github}
              onChange={(e) => updatePersonal("github", e.target.value)}
              placeholder="github.com/username"
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="p-website" className="text-xs text-[#645E55]">
              Portfolio / Website
            </Label>
            <Input
              id="p-website"
              value={profile.personal.website}
              onChange={(e) => updatePersonal("website", e.target.value)}
              placeholder="https://yoursite.dev"
            />
          </div>
        </div>
      </section>

      {/* Summary */}
      <section className="rounded-lg border border-[#E5E0D6] bg-white p-5">
        <h3 className="font-editorial text-lg font-medium text-[#1A1916]">
          Professional Summary
        </h3>
        <Textarea
          className="mt-3 min-h-[96px] resize-y"
          value={profile.summary}
          onChange={(e) => onChange({ ...profile, summary: e.target.value })}
          placeholder="Concise factual overview of your background and core strengths..."
        />
      </section>

      {/* Experience */}
      <section className="rounded-lg border border-[#E5E0D6] bg-white p-5">
        <div className="flex items-center justify-between">
          <h3 className="font-editorial text-lg font-medium text-[#1A1916]">
            Work Experience
          </h3>
          <Button type="button" variant="outline" size="sm" onClick={addExperience}>
            <Plus className="mr-1.5 h-3.5 w-3.5" />
            Add Role
          </Button>
        </div>

        {profile.experience.length === 0 ? (
          <p className="mt-3 text-sm text-[#645E55]">
            No roles added yet. Add your verified work experience above.
          </p>
        ) : (
          <div className="mt-4 space-y-4">
            {profile.experience.map((exp, idx) => (
              <div
                key={exp.id || idx}
                className="rounded-md border border-[#E5E0D6] bg-[#FAF8F4] p-4"
              >
                <div className="mb-3 flex items-center justify-between">
                  <span className="font-mono-label text-[11px] uppercase tracking-wider text-[#645E55]">
                    Role #{idx + 1}
                  </span>
                  <div className="flex items-center gap-1">
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      disabled={idx === 0}
                      onClick={() => moveExperience(idx, -1)}
                      className="h-7 w-7 p-0"
                      aria-label="Move role up"
                    >
                      <ArrowUp className="h-3.5 w-3.5" />
                    </Button>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      disabled={idx === profile.experience.length - 1}
                      onClick={() => moveExperience(idx, 1)}
                      className="h-7 w-7 p-0"
                      aria-label="Move role down"
                    >
                      <ArrowDown className="h-3.5 w-3.5" />
                    </Button>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => removeExperience(idx)}
                      className="h-7 w-7 p-0 text-destructive hover:text-destructive"
                      aria-label="Remove role"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                </div>

                <div className="grid gap-2.5 sm:grid-cols-2">
                  <Input
                    value={exp.position}
                    onChange={(e) =>
                      updateExperience(idx, { position: e.target.value })
                    }
                    placeholder="Position title"
                  />
                  <Input
                    value={exp.company}
                    onChange={(e) =>
                      updateExperience(idx, { company: e.target.value })
                    }
                    placeholder="Company name"
                  />
                  <Input
                    value={exp.duration}
                    onChange={(e) =>
                      updateExperience(idx, { duration: e.target.value })
                    }
                    placeholder="Duration (e.g. Jan 2022 - Present)"
                  />
                  <Input
                    value={exp.location}
                    onChange={(e) =>
                      updateExperience(idx, { location: e.target.value })
                    }
                    placeholder="Location (optional)"
                  />
                </div>

                <div className="mt-3 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-medium text-[#645E55]">
                      Accomplishment Bullets
                    </span>
                    <button
                      type="button"
                      onClick={() =>
                        updateExperience(idx, { bullets: [...exp.bullets, ""] })
                      }
                      className="text-xs font-medium text-[#1E4D3B] hover:underline"
                    >
                      + Add bullet
                    </button>
                  </div>
                  {exp.bullets.map((b, bIdx) => (
                    <div key={bIdx} className="flex items-start gap-2">
                      <Textarea
                        rows={2}
                        className="min-h-[42px] bg-white text-sm"
                        value={b}
                        onChange={(e) => {
                          const nextBullets = exp.bullets.map((item, j) =>
                            j === bIdx ? e.target.value : item
                          );
                          updateExperience(idx, { bullets: nextBullets });
                        }}
                        placeholder="Describe verified work & measurable impact..."
                      />
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        className="mt-1 h-7 w-7 shrink-0 p-0 text-[#645E55] hover:text-destructive"
                        onClick={() =>
                          updateExperience(idx, {
                            bullets: exp.bullets.filter((_, j) => j !== bIdx),
                          })
                        }
                        aria-label="Delete bullet"
                      >
                        <X className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Skills */}
      <section className="rounded-lg border border-[#E5E0D6] bg-white p-5">
        <h3 className="font-editorial text-lg font-medium text-[#1A1916]">
          Verified Skills
        </h3>
        <p className="mt-0.5 text-xs text-[#645E55]">
          Only skills listed here or evidenced in your roles will be included when tailoring.
        </p>

        <div className="mt-3 flex gap-2">
          <Input
            value={skillInput}
            onChange={(e) => setSkillInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === ",") {
                e.preventDefault();
                commitSkills(skillInput);
              }
            }}
            placeholder="Type a skill (or comma-separated list) and press Enter"
          />
          <Button
            type="button"
            variant="outline"
            onClick={() => commitSkills(skillInput)}
          >
            Add
          </Button>
        </div>

        {profile.skills.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {profile.skills.map((skill, idx) => (
              <span
                key={`${skill}-${idx}`}
                className="inline-flex items-center gap-1 rounded-full border border-[#D5CEC2] bg-[#FAF8F4] px-2.5 py-1 text-xs font-medium text-[#1A1916]"
              >
                {skill}
                <button
                  type="button"
                  onClick={() =>
                    onChange({
                      ...profile,
                      skills: profile.skills.filter((_, i) => i !== idx),
                    })
                  }
                  className="ml-0.5 rounded-full p-0.5 text-[#645E55] hover:bg-[#E5E0D6] hover:text-[#1A1916]"
                  aria-label={`Remove ${skill}`}
                >
                  <X className="h-3 w-3" />
                </button>
              </span>
            ))}
          </div>
        )}
      </section>

      {/* Projects */}
      <section className="rounded-lg border border-[#E5E0D6] bg-white p-5">
        <div className="flex items-center justify-between">
          <h3 className="font-editorial text-lg font-medium text-[#1A1916]">
            Projects
          </h3>
          <Button type="button" variant="outline" size="sm" onClick={addProject}>
            <Plus className="mr-1.5 h-3.5 w-3.5" />
            Add Project
          </Button>
        </div>
        {profile.projects.length > 0 && (
          <div className="mt-4 space-y-4">
            {profile.projects.map((proj, idx) => (
              <div
                key={proj.id || idx}
                className="rounded-md border border-[#E5E0D6] bg-[#FAF8F4] p-4"
              >
                <div className="mb-2 flex items-center justify-between">
                  <span className="font-mono-label text-[11px] uppercase tracking-wider text-[#645E55]">
                    Project #{idx + 1}
                  </span>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => removeProject(idx)}
                    className="h-7 w-7 p-0 text-destructive hover:text-destructive"
                    aria-label="Remove project"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
                <div className="grid gap-2.5 sm:grid-cols-2">
                  <Input
                    value={proj.name}
                    onChange={(e) =>
                      updateProject(idx, { name: e.target.value })
                    }
                    placeholder="Project name"
                  />
                  <Input
                    value={proj.duration}
                    onChange={(e) =>
                      updateProject(idx, { duration: e.target.value })
                    }
                    placeholder="Year / Duration"
                  />
                  <Input
                    value={proj.url}
                    onChange={(e) => updateProject(idx, { url: e.target.value })}
                    placeholder="Repository or live URL"
                  />
                  <Input
                    value={proj.technologies.join(", ")}
                    onChange={(e) =>
                      updateProject(idx, {
                        technologies: e.target.value
                          .split(",")
                          .map((t) => t.trim())
                          .filter(Boolean),
                      })
                    }
                    placeholder="Technologies (comma-separated)"
                  />
                </div>
                <div className="mt-3 space-y-2">
                  {proj.bullets.map((b, bIdx) => (
                    <div key={bIdx} className="flex items-start gap-2">
                      <Input
                        className="bg-white"
                        value={b}
                        onChange={(e) =>
                          updateProject(idx, {
                            bullets: proj.bullets.map((item, j) =>
                              j === bIdx ? e.target.value : item
                            ),
                          })
                        }
                        placeholder="Project outcome or technical detail..."
                      />
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        className="h-9 w-9 shrink-0 p-0 text-[#645E55]"
                        onClick={() =>
                          updateProject(idx, {
                            bullets: proj.bullets.filter((_, j) => j !== bIdx),
                          })
                        }
                      >
                        <X className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  ))}
                  <button
                    type="button"
                    onClick={() =>
                      updateProject(idx, { bullets: [...proj.bullets, ""] })
                    }
                    className="text-xs font-medium text-[#1E4D3B] hover:underline"
                  >
                    + Add project bullet
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Education */}
      <section className="rounded-lg border border-[#E5E0D6] bg-white p-5">
        <div className="flex items-center justify-between">
          <h3 className="font-editorial text-lg font-medium text-[#1A1916]">
            Education
          </h3>
          <Button type="button" variant="outline" size="sm" onClick={addEducation}>
            <Plus className="mr-1.5 h-3.5 w-3.5" />
            Add Education
          </Button>
        </div>
        {profile.education.length > 0 && (
          <div className="mt-4 space-y-3">
            {profile.education.map((edu, idx) => (
              <div
                key={edu.id || idx}
                className="rounded-md border border-[#E5E0D6] bg-[#FAF8F4] p-4"
              >
                <div className="mb-2 flex items-center justify-between">
                  <span className="font-mono-label text-[11px] uppercase tracking-wider text-[#645E55]">
                    Education #{idx + 1}
                  </span>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => removeEducation(idx)}
                    className="h-7 w-7 p-0 text-destructive hover:text-destructive"
                    aria-label="Remove education"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
                <div className="grid gap-2.5 sm:grid-cols-2">
                  <Input
                    value={edu.institution}
                    onChange={(e) =>
                      updateEducation(idx, { institution: e.target.value })
                    }
                    placeholder="University / School"
                  />
                  <Input
                    value={edu.degree}
                    onChange={(e) =>
                      updateEducation(idx, { degree: e.target.value })
                    }
                    placeholder="Degree (e.g. B.S.)"
                  />
                  <Input
                    value={edu.field}
                    onChange={(e) =>
                      updateEducation(idx, { field: e.target.value })
                    }
                    placeholder="Field of study"
                  />
                  <Input
                    value={edu.duration}
                    onChange={(e) =>
                      updateEducation(idx, { duration: e.target.value })
                    }
                    placeholder="Years (e.g. 2016 - 2020)"
                  />
                  <Input
                    value={edu.gpa}
                    onChange={(e) =>
                      updateEducation(idx, { gpa: e.target.value })
                    }
                    placeholder="GPA (optional)"
                  />
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Certifications & Languages */}
      <section className="rounded-lg border border-[#E5E0D6] bg-white p-5">
        <div className="flex items-center justify-between">
          <h3 className="font-editorial text-lg font-medium text-[#1A1916]">
            Certifications & Languages
          </h3>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={addCertification}
          >
            <Plus className="mr-1.5 h-3.5 w-3.5" />
            Add Certification
          </Button>
        </div>

        {profile.certifications.length > 0 && (
          <div className="mt-3 space-y-2.5">
            {profile.certifications.map((cert, idx) => (
              <div
                key={idx}
                className="rounded-md border border-[#E5E0D6] bg-[#FAF8F4] p-3 space-y-2"
              >
                <div className="grid gap-2 sm:grid-cols-[1fr_1fr_96px_32px]">
                  <Input
                    className="bg-white"
                    value={cert.name}
                    onChange={(e) =>
                      onChange({
                        ...profile,
                        certifications: profile.certifications.map((c, i) =>
                          i === idx ? { ...c, name: e.target.value } : c
                        ),
                      })
                    }
                    placeholder="Certification name"
                  />
                  <Input
                    className="bg-white"
                    value={cert.issuer}
                    onChange={(e) =>
                      onChange({
                        ...profile,
                        certifications: profile.certifications.map((c, i) =>
                          i === idx ? { ...c, issuer: e.target.value } : c
                        ),
                      })
                    }
                    placeholder="Issuer"
                  />
                  <Input
                    className="bg-white"
                    value={cert.date}
                    onChange={(e) =>
                      onChange({
                        ...profile,
                        certifications: profile.certifications.map((c, i) =>
                          i === idx ? { ...c, date: e.target.value } : c
                        ),
                      })
                    }
                    placeholder="Year"
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="h-9 w-8 p-0 text-[#645E55] hover:text-destructive"
                    onClick={() =>
                      onChange({
                        ...profile,
                        certifications: profile.certifications.filter(
                          (_, i) => i !== idx
                        ),
                      })
                    }
                    aria-label="Remove certification"
                  >
                    <X className="h-3.5 w-3.5" />
                  </Button>
                </div>
                <Input
                  className="bg-white text-xs"
                  value={cert.url || ""}
                  onChange={(e) =>
                    onChange({
                      ...profile,
                      certifications: profile.certifications.map((c, i) =>
                        i === idx ? { ...c, url: e.target.value } : c
                      ),
                    })
                  }
                  placeholder="Credential / verification URL (optional, e.g. https://credly.com/badges/...)"
                />
              </div>
            ))}
          </div>
        )}

        <div className="mt-4 flex gap-2">
          <Input
            value={langInput}
            onChange={(e) => setLangInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                commitLanguage(langInput);
              }
            }}
            placeholder="Add language (e.g. English (Native)) and press Enter"
          />
          <Button
            type="button"
            variant="outline"
            onClick={() => commitLanguage(langInput)}
          >
            Add
          </Button>
        </div>

        {profile.languages.length > 0 && (
          <div className="mt-2.5 flex flex-wrap gap-1.5">
            {profile.languages.map((lang, idx) => (
              <span
                key={`${lang}-${idx}`}
                className="inline-flex items-center gap-1 rounded-full border border-[#D5CEC2] bg-[#FAF8F4] px-2.5 py-1 text-xs text-[#1A1916]"
              >
                {lang}
                <button
                  type="button"
                  onClick={() =>
                    onChange({
                      ...profile,
                      languages: profile.languages.filter((_, i) => i !== idx),
                    })
                  }
                  className="ml-0.5 text-[#645E55] hover:text-[#1A1916]"
                >
                  <X className="h-3 w-3" />
                </button>
              </span>
            ))}
          </div>
        )}
      </section>

      {/* Custom sections preserved from parser */}
      {profile.custom_sections.length > 0 && (
        <section className="rounded-lg border border-[#E5E0D6] bg-white p-5">
          <h3 className="font-editorial text-lg font-medium text-[#1A1916]">
            Additional Parsed Sections
          </h3>
          <div className="mt-3 space-y-3">
            {profile.custom_sections.map((cs, idx) => (
              <div
                key={cs.id || idx}
                className="rounded-md border border-[#E5E0D6] bg-[#FAF8F4] p-3"
              >
                <div className="flex items-center justify-between">
                  <span className="text-sm font-medium text-[#1A1916]">
                    {cs.title}
                  </span>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="h-7 w-7 p-0 text-[#645E55] hover:text-destructive"
                    onClick={() =>
                      onChange({
                        ...profile,
                        custom_sections: profile.custom_sections.filter(
                          (_, i) => i !== idx
                        ),
                      })
                    }
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
                <Textarea
                  rows={2}
                  className="mt-2 bg-white text-xs"
                  value={cs.items.join("\n")}
                  onChange={(e) => {
                    const lines = e.target.value
                      .split("\n")
                      .map((l) => l.trim())
                      .filter(Boolean);
                    onChange({
                      ...profile,
                      custom_sections: profile.custom_sections.map((sec, i) =>
                        i === idx
                          ? { ...sec, items: lines, raw_text: e.target.value }
                          : sec
                      ),
                    });
                  }}
                />
              </div>
            ))}
          </div>
        </section>
      )}

      <div className="flex justify-end">
        <Button
          type="button"
          onClick={onContinueToJD}
          className="bg-[#1E4D3B] text-white hover:bg-[#173B2D]"
        >
          Continue to Job Description & Gaps →
        </Button>
      </div>
    </div>
  );
}
