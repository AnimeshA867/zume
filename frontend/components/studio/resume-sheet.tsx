"use client";

import React from "react";
import { FileText } from "lucide-react";
import { isProfileEmpty, type CandidateProfile, type TemplateId } from "@/lib/types";

interface ResumeSheetProps {
  profile: CandidateProfile;
  templateId: TemplateId;
  density?: "standard" | "compact";
  badgeLabel?: string;
}

const TEMPLATE_STYLES: Record<
  TemplateId,
  {
    wrapper: string;
    nameClass: string;
    headlineClass: string;
    headerBorder: string;
    sectionHeading: string;
    accentHex: string;
  }
> = {
  editorial: {
    wrapper: "font-studio text-[#1A1916]",
    nameClass: "font-editorial text-[26px] font-semibold tracking-tight text-[#1A1916]",
    headlineClass: "text-[13px] font-medium text-[#1E4D3B] mt-0.5",
    headerBorder: "border-b-2 border-[#1E4D3B] pb-3.5",
    sectionHeading:
      "font-editorial text-[13.5px] font-semibold tracking-wide text-[#1E4D3B] border-b border-[#E5E0D6] pb-1 mb-2.5",
    accentHex: "#1E4D3B",
  },
  executive: {
    wrapper: "font-editorial text-[#141413]",
    nameClass: "font-editorial text-[25px] font-bold tracking-tight text-[#141413] uppercase",
    headlineClass: "font-studio text-[12px] tracking-[0.08em] uppercase text-[#57524A] mt-0.5",
    headerBorder: "border-b border-[#1A1916] pb-3",
    sectionHeading:
      "font-studio text-[10.5px] font-bold tracking-[0.14em] uppercase text-[#1A1916] border-b border-[#1A1916]/30 pb-1 mb-2.5",
    accentHex: "#1A1916",
  },
  minimal: {
    wrapper: "font-studio text-[#1A1916]",
    nameClass: "font-studio text-[23px] font-semibold tracking-tight text-[#1A1916]",
    headlineClass: "text-[12.5px] text-[#645E55] mt-0.5",
    headerBorder: "border-b border-[#E5E0D6] pb-3.5",
    sectionHeading:
      "font-mono-label text-[10.5px] font-semibold tracking-[0.12em] uppercase text-[#645E55] mb-2",
    accentHex: "#645E55",
  },
};

function cleanLink(url: string): string {
  return url.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "");
}

function toHref(url: string): string {
  if (/^https?:\/\//i.test(url)) return url;
  return `https://${url}`;
}

export function ResumeSheet({
  profile,
  templateId,
  density = "standard",
  badgeLabel,
}: ResumeSheetProps) {
  const style = TEMPLATE_STYLES[templateId];
  const empty = isProfileEmpty(profile);
  const compact = density === "compact";

  if (empty) {
    return (
      <div className="resume-print-sheet mx-auto flex min-h-[760px] w-full max-w-[8.2in] flex-col items-center justify-center rounded-sm border border-[#E5E0D6] bg-white px-10 py-16 text-center shadow-[0_12px_32px_-12px_rgba(26,25,22,0.10)]">
        <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-full border border-[#E5E0D6] bg-[#F7F5F0]">
          <FileText className="h-5 w-5 text-[#645E55]" />
        </div>
        <h3 className="font-editorial text-xl font-medium text-[#1A1916]">
          Your archival resume sheet is blank
        </h3>
        <p className="mt-2 max-w-sm text-sm leading-relaxed text-[#645E55]">
          Upload an existing PDF, DOCX, or TXT resume on the left, enter your real
          details manually, or load the sample profile to explore the workflow.
        </p>
      </div>
    );
  }

  const p = profile.personal;
  const contactItems: Array<{ label: string; href?: string }> = [
    p.location ? { label: p.location } : null,
    p.phone ? { label: p.phone } : null,
    p.email ? { label: p.email, href: `mailto:${p.email}` } : null,
    p.linkedin ? { label: cleanLink(p.linkedin), href: toHref(p.linkedin) } : null,
    p.github ? { label: cleanLink(p.github), href: toHref(p.github) } : null,
    p.website ? { label: cleanLink(p.website), href: toHref(p.website) } : null,
  ].filter((item): item is { label: string; href?: string } => item !== null);

  return (
    <div className="relative mx-auto w-full max-w-[8.2in]">
      {badgeLabel && (
        <div className="no-print mb-2 flex justify-end">
          <span className="font-mono-label inline-flex items-center rounded border border-[#E5E0D6] bg-white px-2 py-0.5 text-[10px] uppercase tracking-wider text-[#645E55]">
            {badgeLabel}
          </span>
        </div>
      )}

      <article
        className={`resume-print-sheet min-h-[760px] w-full rounded-sm border border-[#E5E0D6] bg-white shadow-[0_14px_36px_-14px_rgba(26,25,22,0.12)] ${
          compact ? "px-7 py-7" : "px-9 py-9"
        } ${style.wrapper}`}
      >
        {/* Header */}
        <header className={style.headerBorder}>
          <h1 className={style.nameClass}>{p.name || "Candidate Name"}</h1>
          {p.headline && <p className={style.headlineClass}>{p.headline}</p>}
          {contactItems.length > 0 && (
            <p className="mt-2 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[11.5px] text-[#4C4740]">
              {contactItems.map((item, idx) => (
                <React.Fragment key={`${item.label}-${idx}`}>
                  {idx > 0 && <span className="text-[#C7BFB2]">·</span>}
                  {item.href ? (
                    <a
                      href={item.href}
                      target={item.href.startsWith("mailto:") ? undefined : "_blank"}
                      rel={
                        item.href.startsWith("mailto:")
                          ? undefined
                          : "noopener noreferrer"
                      }
                      className="hover:text-[#1E4D3B] hover:underline"
                    >
                      {item.label}
                    </a>
                  ) : (
                    <span>{item.label}</span>
                  )}
                </React.Fragment>
              ))}
            </p>
          )}
        </header>

        <div
          className={`mt-4 text-[#262420] ${
            compact
              ? "space-y-3 text-[11px] leading-[1.38]"
              : "space-y-4 text-[12px] leading-[1.48]"
          }`}
        >
          {/* Summary */}
          {profile.summary.trim() && (
            <section className="resume-entry">
              <h2 className={`resume-section-heading ${style.sectionHeading}`}>
                Summary
              </h2>
              <p className="text-[#2D2A26]">{profile.summary}</p>
            </section>
          )}

          {/* Experience */}
          {profile.experience.length > 0 && (
            <section>
              <h2 className={`resume-section-heading ${style.sectionHeading}`}>
                Experience
              </h2>
              <div className={compact ? "space-y-2.5" : "space-y-3.5"}>
                {profile.experience.map((exp, idx) => (
                  <div key={exp.id || idx} className="resume-entry">
                    <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                      <div className="font-semibold text-[#1A1916]">
                        {exp.position || "Role"}
                        {exp.company && (
                          <span className="font-normal text-[#4C4740]">
                            {" "}
                            · {exp.company}
                          </span>
                        )}
                      </div>
                      <div className="font-mono-label text-[10.5px] text-[#645E55]">
                        {[exp.location, exp.duration].filter(Boolean).join(" · ")}
                      </div>
                    </div>
                    {exp.bullets.length > 0 && (
                      <ul className="mt-1.5 list-disc space-y-1 pl-4 text-[#2D2A26]">
                        {exp.bullets.map((b, bIdx) => (
                          <li key={bIdx}>{b}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Projects */}
          {profile.projects.length > 0 && (
            <section>
              <h2 className={`resume-section-heading ${style.sectionHeading}`}>
                Projects
              </h2>
              <div className={compact ? "space-y-2" : "space-y-3"}>
                {profile.projects.map((proj, idx) => (
                  <div key={proj.id || idx} className="resume-entry">
                    <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                      <div className="font-semibold text-[#1A1916]">
                        {proj.name || "Project"}
                        {proj.role && (
                          <span className="font-normal text-[#4C4740]">
                            {" "}
                            · {proj.role}
                          </span>
                        )}
                        {proj.technologies.length > 0 && (
                          <span className="font-normal text-[#645E55]">
                            {" "}
                            ({proj.technologies.join(", ")})
                          </span>
                        )}
                      </div>
                      <div className="font-mono-label flex items-center gap-1.5 text-[10.5px] text-[#645E55]">
                        {proj.url && (
                          <a
                            href={toHref(proj.url)}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="hover:text-[#1E4D3B] hover:underline"
                          >
                            {cleanLink(proj.url)}
                          </a>
                        )}
                        {proj.url && proj.duration && <span>·</span>}
                        {proj.duration && <span>{proj.duration}</span>}
                      </div>
                    </div>
                    {proj.bullets.length > 0 && (
                      <ul className="mt-1 list-disc space-y-1 pl-4 text-[#2D2A26]">
                        {proj.bullets.map((b, bIdx) => (
                          <li key={bIdx}>{b}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Skills */}
          {profile.skills.length > 0 && (
            <section className="resume-entry">
              <h2 className={`resume-section-heading ${style.sectionHeading}`}>
                Skills
              </h2>
              <p className="text-[#2D2A26]">{profile.skills.join(" · ")}</p>
            </section>
          )}

          {/* Education */}
          {profile.education.length > 0 && (
            <section>
              <h2 className={`resume-section-heading ${style.sectionHeading}`}>
                Education
              </h2>
              <div className={compact ? "space-y-1.5" : "space-y-2.5"}>
                {profile.education.map((edu, idx) => (
                  <div key={edu.id || idx} className="resume-entry">
                    <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                      <div>
                        <span className="font-semibold text-[#1A1916]">
                          {[edu.degree, edu.field].filter(Boolean).join(" in ") ||
                            "Degree"}
                        </span>
                        {edu.institution && (
                          <span className="text-[#4C4740]">
                            {" "}
                            · {edu.institution}
                          </span>
                        )}
                      </div>
                      <div className="font-mono-label text-[10.5px] text-[#645E55]">
                        {[edu.duration, edu.gpa ? `GPA ${edu.gpa}` : ""]
                          .filter(Boolean)
                          .join(" · ")}
                      </div>
                    </div>
                    {edu.highlights.length > 0 && (
                      <p className="mt-0.5 text-[11.5px] text-[#4C4740]">
                        {edu.highlights.join(" · ")}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Certifications */}
          {profile.certifications.length > 0 && (
            <section className="resume-entry">
              <h2 className={`resume-section-heading ${style.sectionHeading}`}>
                Certifications
              </h2>
              <ul className="space-y-1 text-[#2D2A26]">
                {profile.certifications.map((cert, idx) => (
                  <li key={`${cert.name}-${idx}`}>
                    {cert.url?.trim() ? (
                      <a
                        href={toHref(cert.url)}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="font-medium text-[#1A1916] hover:text-[#1E4D3B] hover:underline"
                      >
                        {cert.name}
                        <span className="no-print ml-1 text-[10px] text-[#1E4D3B]">
                          ↗
                        </span>
                      </a>
                    ) : (
                      <span className="font-medium text-[#1A1916]">{cert.name}</span>
                    )}
                    {(cert.issuer || cert.date) && (
                      <span className="text-[#645E55]">
                        {" "}
                        — {[cert.issuer, cert.date].filter(Boolean).join(" · ")}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          )}

          {/* Languages */}
          {profile.languages.length > 0 && (
            <section className="resume-entry">
              <h2 className={`resume-section-heading ${style.sectionHeading}`}>
                Languages
              </h2>
              <p className="text-[#2D2A26]">{profile.languages.join(" · ")}</p>
            </section>
          )}

          {/* Custom Sections */}
          {profile.custom_sections.map((cs, idx) => (
            <section key={cs.id || idx} className="resume-entry">
              <h2 className={`resume-section-heading ${style.sectionHeading}`}>
                {cs.title || "Additional"}
              </h2>
              {cs.items.length > 0 ? (
                <ul className="list-disc space-y-1 pl-4 text-[#2D2A26]">
                  {cs.items.map((item, iIdx) => (
                    <li key={iIdx}>{item}</li>
                  ))}
                </ul>
              ) : (
                <p className="whitespace-pre-line text-[#2D2A26]">{cs.raw_text}</p>
              )}
            </section>
          ))}
        </div>
      </article>
    </div>
  );
}
