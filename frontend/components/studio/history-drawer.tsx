"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  BookmarkPlus,
  Database,
  Loader2,
  Trash2,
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useToast } from "@/hooks/use-toast";
import {
  deleteSavedApplication,
  deleteSavedProfile,
  getSavedApplication,
  getSavedProfile,
  listSavedApplications,
  listSavedProfiles,
  saveBaseProfile,
} from "@/lib/api";
import {
  isProfileEmpty,
  type CandidateProfile,
  type SavedApplicationRecord,
  type SavedApplicationSummary,
  type SavedProfileRecord,
  type SavedProfileSummary,
} from "@/lib/types";

interface HistoryDrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  currentProfile: CandidateProfile;
  postgresConnected: boolean;
  onLoadProfile: (record: SavedProfileRecord) => void;
  onLoadApplication: (record: SavedApplicationRecord) => void;
}

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

export function HistoryDrawer({
  open,
  onOpenChange,
  currentProfile,
  postgresConnected,
  onLoadProfile,
  onLoadApplication,
}: HistoryDrawerProps) {
  const [applications, setApplications] = useState<SavedApplicationSummary[]>(
    []
  );
  const [profiles, setProfiles] = useState<SavedProfileSummary[]>([]);
  const [loading, setLoading] = useState(false);
  const [savingProfile, setSavingProfile] = useState(false);
  const [profileLabel, setProfileLabel] = useState("");
  const [storageError, setStorageError] = useState<string | null>(null);
  const { toast } = useToast();

  const refresh = useCallback(async () => {
    setLoading(true);
    setStorageError(null);
    try {
      const [apps, profs] = await Promise.all([
        listSavedApplications(),
        listSavedProfiles(),
      ]);
      setApplications(apps);
      setProfiles(profs);
    } catch (err) {
      setStorageError(
        err instanceof Error
          ? err.message
          : "PostgreSQL unavailable. Run: docker compose up -d"
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (open) {
      void refresh();
    }
  }, [open, refresh]);

  const handleSaveCurrentProfile = async () => {
    if (isProfileEmpty(currentProfile)) return;
    setSavingProfile(true);
    try {
      const label =
        profileLabel.trim() ||
        currentProfile.personal.name.trim() ||
        "My Base Profile";
      await saveBaseProfile(label, currentProfile);
      setProfileLabel("");
      toast({
        title: "Profile saved to PostgreSQL",
        description: `Saved "${label}".`,
      });
      await refresh();
    } catch (err) {
      toast({
        title: "Could not save profile",
        description: err instanceof Error ? err.message : "Database error",
        variant: "destructive",
      });
    } finally {
      setSavingProfile(false);
    }
  };

  const handleOpenApplication = async (id: string) => {
    try {
      const rec = await getSavedApplication(id);
      onLoadApplication(rec);
      onOpenChange(false);
    } catch (err) {
      toast({
        title: "Failed to load application",
        description: err instanceof Error ? err.message : "Database error",
        variant: "destructive",
      });
    }
  };

  const handleOpenProfile = async (id: string) => {
    try {
      const rec = await getSavedProfile(id);
      onLoadProfile(rec);
      onOpenChange(false);
    } catch (err) {
      toast({
        title: "Failed to load profile",
        description: err instanceof Error ? err.message : "Database error",
        variant: "destructive",
      });
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl bg-[#FAF8F4]">
        <DialogHeader>
          <DialogTitle className="font-editorial flex items-center gap-2 text-2xl font-medium text-[#1A1916]">
            <Database className="h-5 w-5 text-[#1E4D3B]" />
            Saved Library (PostgreSQL)
          </DialogTitle>
          <DialogDescription className="text-xs text-[#645E55]">
            {postgresConnected
              ? "Connected locally via Docker Compose. Save base profiles and tailored job applications without losing previous drafts."
              : "Start PostgreSQL and Redis locally with: docker compose up -d"}
          </DialogDescription>
        </DialogHeader>

        {storageError ? (
          <div className="rounded-md border border-[#F3D8B6] bg-[#FDF4E7] p-4 text-xs text-[#92400E]">
            {storageError}
          </div>
        ) : (
          <Tabs defaultValue="applications" className="mt-2">
            <TabsList className="grid w-full grid-cols-2 bg-[#EFECE5]">
              <TabsTrigger value="applications">
                Tailored Applications ({applications.length})
              </TabsTrigger>
              <TabsTrigger value="profiles">
                Saved Profiles ({profiles.length})
              </TabsTrigger>
            </TabsList>

            <TabsContent value="applications" className="mt-4 space-y-2.5">
              {loading ? (
                <div className="flex items-center justify-center py-8 text-xs text-[#645E55]">
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  Loading saved applications...
                </div>
              ) : applications.length === 0 ? (
                <div className="rounded-md border border-dashed border-[#D5CEC2] bg-white p-6 text-center text-xs text-[#645E55]">
                  No tailored applications saved yet. After tailoring in Step 03, click{" "}
                  <strong>Save to History</strong>.
                </div>
              ) : (
                <div className="max-h-[340px] space-y-2 overflow-y-auto pr-1">
                  {applications.map((app) => (
                    <div
                      key={app.id}
                      className="flex items-center justify-between gap-3 rounded-md border border-[#E5E0D6] bg-white p-3"
                    >
                      <div className="min-w-0 flex-1">
                        <div className="truncate text-sm font-medium text-[#1A1916]">
                          {app.role_title || "Target Role"}
                          {app.company_hint ? ` · ${app.company_hint}` : ""}
                        </div>
                        <div className="font-mono-label mt-0.5 text-[11px] text-[#645E55]">
                          {Math.round(app.before_score)}% →{" "}
                          {Math.round(app.after_score)}% · {app.model_used} ·{" "}
                          {formatDate(app.created_at)}
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => void handleOpenApplication(app.id)}
                          className="h-8 text-xs"
                        >
                          Load
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          className="h-8 w-8 p-0 text-[#645E55] hover:text-destructive"
                          onClick={async () => {
                            await deleteSavedApplication(app.id);
                            void refresh();
                          }}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </TabsContent>

            <TabsContent value="profiles" className="mt-4 space-y-3">
              <div className="flex gap-2">
                <Input
                  value={profileLabel}
                  onChange={(e) => setProfileLabel(e.target.value)}
                  placeholder="Label for current profile (e.g. DevOps Master)"
                  className="bg-white text-xs"
                />
                <Button
                  type="button"
                  size="sm"
                  disabled={savingProfile || isProfileEmpty(currentProfile)}
                  onClick={() => void handleSaveCurrentProfile()}
                  className="shrink-0 bg-[#1E4D3B] text-xs text-white hover:bg-[#173B2D]"
                >
                  {savingProfile ? (
                    <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <BookmarkPlus className="mr-1.5 h-3.5 w-3.5" />
                  )}
                  Save Current
                </Button>
              </div>

              {loading ? (
                <div className="flex items-center justify-center py-8 text-xs text-[#645E55]">
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  Loading saved profiles...
                </div>
              ) : profiles.length === 0 ? (
                <div className="rounded-md border border-dashed border-[#D5CEC2] bg-white p-6 text-center text-xs text-[#645E55]">
                  No base profiles saved yet.
                </div>
              ) : (
                <div className="max-h-[290px] space-y-2 overflow-y-auto pr-1">
                  {profiles.map((prof) => (
                    <div
                      key={prof.id}
                      className="flex items-center justify-between gap-3 rounded-md border border-[#E5E0D6] bg-white p-3"
                    >
                      <div className="min-w-0 flex-1">
                        <div className="truncate text-sm font-medium text-[#1A1916]">
                          {prof.label}
                        </div>
                        <div className="font-mono-label mt-0.5 text-[11px] text-[#645E55]">
                          {prof.candidate_name || "Unnamed"} ·{" "}
                          {formatDate(prof.updated_at)}
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => void handleOpenProfile(prof.id)}
                          className="h-8 text-xs"
                        >
                          Load
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          className="h-8 w-8 p-0 text-[#645E55] hover:text-destructive"
                          onClick={async () => {
                            await deleteSavedProfile(prof.id);
                            void refresh();
                          }}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </TabsContent>
          </Tabs>
        )}
      </DialogContent>
    </Dialog>
  );
}
