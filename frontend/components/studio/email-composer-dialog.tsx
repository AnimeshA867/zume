"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  Copy,
  ExternalLink,
  FileDown,
  Mail,
  Send,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/hooks/use-toast";
import type { CandidateProfile, MatchGapReport } from "@/lib/types";

interface EmailComposerDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  profile: CandidateProfile;
  matchReport: MatchGapReport | null;
  onExportPDF: () => void;
}

function buildGroundedDraft(
  profile: CandidateProfile,
  matchReport: MatchGapReport | null
): { to: string; subject: string; body: string } {
  const detectedEmails = matchReport?.jd_analysis.contact_emails ?? [];
  const roleTitle = matchReport?.jd_analysis.role_title?.trim() || "";
  const company = matchReport?.jd_analysis.company_name?.trim() || "";
  const name = profile.personal.name.trim();
  const headline = profile.personal.headline.trim();

  const subjectParts = [
    roleTitle ? `Application for ${roleTitle}` : "Job Application",
    name || "",
  ].filter(Boolean);
  const subject = subjectParts.join(" — ");

  const matchedSkills =
    matchReport?.matched_required_skills.map((m) => m.skill).slice(0, 6) ??
    profile.skills.slice(0, 6);

  const lines: string[] = [
    company ? `Dear ${company} Hiring Team,` : "Hello Hiring Team,",
    "",
    roleTitle
      ? `I am writing to apply for the ${roleTitle} position${
          company ? ` at ${company}` : ""
        }.`
      : `I am writing to express my interest in joining your engineering team.`,
  ];

  if (headline || matchedSkills.length > 0) {
    const roleIntro = headline ? `As a ${headline}` : "With my background";
    const skillClause =
      matchedSkills.length > 0
        ? `, my verified experience includes ${matchedSkills.join(", ")}.`
        : ".";
    lines.push("", `${roleIntro}${skillClause}`);
  } else if (profile.summary.trim()) {
    lines.push("", profile.summary.trim());
  }

  lines.push("", "I have attached my resume PDF for your review.");

  const links = [
    profile.personal.website ? `Portfolio: ${profile.personal.website}` : "",
    profile.personal.github ? `GitHub: ${profile.personal.github}` : "",
    profile.personal.linkedin ? `LinkedIn: ${profile.personal.linkedin}` : "",
  ].filter(Boolean);

  if (links.length > 0) {
    lines.push("", ...links);
  }

  lines.push("", "Best regards,", name || "Candidate");
  if (profile.personal.phone.trim()) {
    lines.push(profile.personal.phone.trim());
  }

  return {
    to: detectedEmails[0] || "",
    subject,
    body: lines.join("\n"),
  };
}

export function EmailComposerDialog({
  open,
  onOpenChange,
  profile,
  matchReport,
  onExportPDF,
}: EmailComposerDialogProps) {
  const detectedEmails = useMemo(
    () => matchReport?.jd_analysis.contact_emails ?? [],
    [matchReport]
  );

  const [to, setTo] = useState("");
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const { toast } = useToast();

  useEffect(() => {
    if (!open) return;
    const draft = buildGroundedDraft(profile, matchReport);
    setTo(draft.to);
    setSubject(draft.subject);
    setBody(draft.body);
  }, [open, profile, matchReport]);

  const gmailUrl = `https://mail.google.com/mail/?view=cm&fs=1&to=${encodeURIComponent(
    to.trim()
  )}&su=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;

  const mailtoUrl = `mailto:${encodeURIComponent(
    to.trim()
  )}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(
        `To: ${to}\nSubject: ${subject}\n\n${body}`
      );
      toast({
        title: "Email copied",
        description: "Recipient, subject, and body copied to clipboard.",
      });
    } catch {
      toast({
        title: "Copy failed",
        description: "Please select and copy the text manually.",
        variant: "destructive",
      });
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto bg-[#FAF8F4]">
        <DialogHeader>
          <DialogTitle className="font-editorial flex items-center gap-2 text-2xl font-medium text-[#1A1916]">
            <Mail className="h-5 w-5 text-[#1E4D3B]" />
            Send Application Email
          </DialogTitle>
          <DialogDescription className="text-xs text-[#645E55]">
            Zero-config composer — auto-extracts hiring email addresses from the job description and drafts strictly from your verified profile. Export your PDF and attach it in your mail client.
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-4">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Label htmlFor="email-to" className="text-xs text-[#645E55]">
                Company Recipient Email
              </Label>
              {detectedEmails.length > 0 ? (
                <span className="font-mono-label rounded bg-[#EBF5F0] px-2 py-0.5 text-[10px] text-[#1E4D3B]">
                  {detectedEmails.length} email(s) found in JD
                </span>
              ) : (
                <span className="font-mono-label rounded bg-[#FDF4E7] px-2 py-0.5 text-[10px] text-[#92400E]">
                  No email detected in JD — enter manually
                </span>
              )}
            </div>
            <Input
              id="email-to"
              type="email"
              className="bg-white"
              value={to}
              onChange={(e) => setTo(e.target.value)}
              placeholder="careers@company.com"
            />
            {detectedEmails.length > 1 && (
              <div className="flex flex-wrap gap-1.5 pt-1">
                {detectedEmails.map((addr) => (
                  <button
                    key={addr}
                    type="button"
                    onClick={() => setTo(addr)}
                    className={`rounded-full border px-2.5 py-0.5 text-[11px] ${
                      to.toLowerCase() === addr.toLowerCase()
                        ? "border-[#1E4D3B] bg-[#EBF5F0] font-medium text-[#1E4D3B]"
                        : "border-[#E5E0D6] bg-white text-[#645E55] hover:text-[#1A1916]"
                    }`}
                  >
                    {addr}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="email-subject" className="text-xs text-[#645E55]">
              Subject
            </Label>
            <Input
              id="email-subject"
              className="bg-white"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="email-body" className="text-xs text-[#645E55]">
              Grounded Message Body
            </Label>
            <Textarea
              id="email-body"
              rows={10}
              className="bg-white text-sm leading-relaxed"
              value={body}
              onChange={(e) => setBody(e.target.value)}
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#E5E0D6] pt-3">
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={onExportPDF}
              >
                <FileDown className="mr-1.5 h-3.5 w-3.5" />
                Export PDF First
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void handleCopy()}
              >
                <Copy className="mr-1.5 h-3.5 w-3.5" />
                Copy
              </Button>
            </div>

            <div className="flex flex-wrap gap-2">
              <Button type="button" variant="outline" size="sm" asChild>
                <a href={mailtoUrl}>
                  <Send className="mr-1.5 h-3.5 w-3.5" />
                  Mail App
                </a>
              </Button>
              <Button
                type="button"
                size="sm"
                className="bg-[#1E4D3B] text-white hover:bg-[#173B2D]"
                asChild
              >
                <a href={gmailUrl} target="_blank" rel="noopener noreferrer">
                  <ExternalLink className="mr-1.5 h-3.5 w-3.5" />
                  Open in Gmail
                </a>
              </Button>
            </div>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
