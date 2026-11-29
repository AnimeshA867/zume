from collections import OrderedDict
import json
import logging
import os
import uuid
from typing import List, Optional

import psycopg
from psycopg.rows import dict_row
import redis

from models import (
    CandidateProfile,
    SaveApplicationRequest,
    SavedApplicationRecord,
    SavedApplicationSummary,
    SavedProfileRecord,
    SavedProfileSummary,
    SaveProfileRequest,
    TailorResumeResponse,
)

logger = logging.getLogger(__name__)


class StorageUnavailableError(Exception):
    """Raised when PostgreSQL is unavailable for a requested persistence operation."""


class RedisTailorCache:
    """Persistent Redis-backed cache for Gemini tailor responses with in-memory fallback."""

    def __init__(
        self,
        redis_url: Optional[str] = None,
        ttl_seconds: int = 60 * 60 * 24 * 7,
        max_memory_entries: int = 64,
        key_prefix: str = "zume:tailor:",
        enabled: bool = True,
    ) -> None:
        self.redis_url = redis_url or os.getenv("REDIS_URL", "redis://localhost:6379/0")
        self.ttl_seconds = ttl_seconds
        self.max_memory_entries = max_memory_entries
        self.key_prefix = key_prefix
        self.enabled = enabled
        self._memory: OrderedDict[str, str] = OrderedDict()
        self._client = None

    def _get_client(self):
        if not self.enabled:
            raise RuntimeError("Redis disabled for this cache instance")
        if self._client is None:
            self._client = redis.from_url(
                self.redis_url,
                socket_connect_timeout=1.5,
                socket_timeout=1.5,
                decode_responses=True,
            )
        return self._client

    def ping(self) -> bool:
        try:
            return bool(self._get_client().ping())
        except Exception:
            return False

    def get(self, cache_key: str) -> Optional[TailorResumeResponse]:
        namespaced = f"{self.key_prefix}{cache_key}"
        try:
            raw = self._get_client().get(namespaced)
            if raw:
                return TailorResumeResponse.model_validate_json(raw)
        except Exception as exc:
            logger.debug(f"Redis get skipped ({exc}); using memory fallback")

        raw_mem = self._memory.get(namespaced)
        if raw_mem:
            self._memory.move_to_end(namespaced)
            return TailorResumeResponse.model_validate_json(raw_mem)
        return None

    def set(self, cache_key: str, response: TailorResumeResponse) -> None:
        namespaced = f"{self.key_prefix}{cache_key}"
        serialized = response.model_dump_json()

        self._memory[namespaced] = serialized
        self._memory.move_to_end(namespaced)
        while len(self._memory) > self.max_memory_entries:
            self._memory.popitem(last=False)

        try:
            self._get_client().setex(namespaced, self.ttl_seconds, serialized)
        except Exception as exc:
            logger.debug(f"Redis set skipped ({exc}); stored in memory fallback")

    def delete(self, cache_key: str) -> None:
        namespaced = f"{self.key_prefix}{cache_key}"
        self._memory.pop(namespaced, None)
        try:
            self._get_client().delete(namespaced)
        except Exception:
            pass


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS saved_profiles (
    id TEXT PRIMARY KEY,
    label TEXT NOT NULL,
    candidate_name TEXT NOT NULL DEFAULT '',
    headline TEXT NOT NULL DEFAULT '',
    profile_json JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS tailored_applications (
    id TEXT PRIMARY KEY,
    role_title TEXT NOT NULL DEFAULT '',
    company_hint TEXT NOT NULL DEFAULT '',
    job_description TEXT NOT NULL,
    base_profile_json JSONB NOT NULL,
    tailor_response_json JSONB NOT NULL,
    before_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    after_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    model_used TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""


class PostgresStore:
    """Local PostgreSQL store for saved base profiles and tailored application history."""

    def __init__(self, database_url: Optional[str] = None) -> None:
        self.database_url = database_url or os.getenv(
            "DATABASE_URL", "postgresql://zume:zume@localhost:5432/zume"
        )
        self._schema_initialized = False

    def _connect(self) -> psycopg.Connection:
        try:
            return psycopg.connect(
                self.database_url,
                connect_timeout=2,
                row_factory=dict_row,
            )
        except Exception as exc:
            raise StorageUnavailableError(
                "PostgreSQL is unavailable. Start it with: docker compose up -d"
            ) from exc

    def _ensure_schema(self, conn: psycopg.Connection) -> None:
        if self._schema_initialized:
            return
        with conn.cursor() as cur:
            cur.execute(SCHEMA_SQL)
        conn.commit()
        self._schema_initialized = True

    def ping(self) -> bool:
        try:
            with self._connect() as conn:
                self._ensure_schema(conn)
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
            return True
        except Exception:
            return False

    # --- Saved Base Profiles ---

    def save_profile(self, req: SaveProfileRequest) -> SavedProfileRecord:
        profile_id = req.profile_id or str(uuid.uuid4())
        label = req.label.strip() or req.profile.personal.name.strip() or "Untitled Profile"
        candidate_name = req.profile.personal.name.strip()
        headline = req.profile.personal.headline.strip()
        payload_json = req.profile.model_dump_json()

        with self._connect() as conn:
            self._ensure_schema(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO saved_profiles (id, label, candidate_name, headline, profile_json, updated_at)
                    VALUES (%s, %s, %s, %s, %s::jsonb, NOW())
                    ON CONFLICT (id) DO UPDATE SET
                        label = EXCLUDED.label,
                        candidate_name = EXCLUDED.candidate_name,
                        headline = EXCLUDED.headline,
                        profile_json = EXCLUDED.profile_json,
                        updated_at = NOW()
                    RETURNING id, label, candidate_name, headline, profile_json, updated_at
                    """,
                    (profile_id, label, candidate_name, headline, payload_json),
                )
                row = cur.fetchone()
            conn.commit()

        return SavedProfileRecord(
            id=row["id"],
            label=row["label"],
            candidate_name=row["candidate_name"],
            headline=row["headline"],
            updated_at=row["updated_at"].isoformat(),
            profile=CandidateProfile.model_validate(row["profile_json"]),
        )

    def list_profiles(self) -> List[SavedProfileSummary]:
        with self._connect() as conn:
            self._ensure_schema(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, label, candidate_name, headline, updated_at
                    FROM saved_profiles
                    ORDER BY updated_at DESC
                    LIMIT 50
                    """
                )
                rows = cur.fetchall()
        return [
            SavedProfileSummary(
                id=r["id"],
                label=r["label"],
                candidate_name=r["candidate_name"],
                headline=r["headline"],
                updated_at=r["updated_at"].isoformat(),
            )
            for r in rows
        ]

    def get_profile(self, profile_id: str) -> Optional[SavedProfileRecord]:
        with self._connect() as conn:
            self._ensure_schema(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, label, candidate_name, headline, profile_json, updated_at
                    FROM saved_profiles
                    WHERE id = %s
                    """,
                    (profile_id,),
                )
                row = cur.fetchone()
        if not row:
            return None
        return SavedProfileRecord(
            id=row["id"],
            label=row["label"],
            candidate_name=row["candidate_name"],
            headline=row["headline"],
            updated_at=row["updated_at"].isoformat(),
            profile=CandidateProfile.model_validate(row["profile_json"]),
        )

    def delete_profile(self, profile_id: str) -> bool:
        with self._connect() as conn:
            self._ensure_schema(conn)
            with conn.cursor() as cur:
                cur.execute("DELETE FROM saved_profiles WHERE id = %s", (profile_id,))
                deleted = cur.rowcount > 0
            conn.commit()
        return deleted

    # --- Saved Tailored Applications ---

    def save_application(self, req: SaveApplicationRequest) -> SavedApplicationRecord:
        app_id = str(uuid.uuid4())
        role_title = (
            req.role_title.strip()
            or req.tailor_response.after_match.jd_analysis.role_title
            or "Target Role"
        )
        company_hint = req.company_hint.strip()
        before_score = req.tailor_response.before_match.overall_score
        after_score = req.tailor_response.after_match.overall_score
        model_used = req.tailor_response.model_used

        with self._connect() as conn:
            self._ensure_schema(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO tailored_applications (
                        id, role_title, company_hint, job_description,
                        base_profile_json, tailor_response_json,
                        before_score, after_score, model_used, created_at
                    )
                    VALUES (%s, %s, %s, %s, %s::jsonb, %s::jsonb, %s, %s, %s, NOW())
                    RETURNING *
                    """,
                    (
                        app_id,
                        role_title,
                        company_hint,
                        req.job_description,
                        req.base_profile.model_dump_json(),
                        req.tailor_response.model_dump_json(),
                        before_score,
                        after_score,
                        model_used,
                    ),
                )
                row = cur.fetchone()
            conn.commit()

        return SavedApplicationRecord(
            id=row["id"],
            role_title=row["role_title"],
            company_hint=row["company_hint"],
            before_score=row["before_score"],
            after_score=row["after_score"],
            model_used=row["model_used"],
            created_at=row["created_at"].isoformat(),
            job_description=row["job_description"],
            base_profile=CandidateProfile.model_validate(row["base_profile_json"]),
            tailor_response=TailorResumeResponse.model_validate(
                row["tailor_response_json"]
            ),
        )

    def list_applications(self) -> List[SavedApplicationSummary]:
        with self._connect() as conn:
            self._ensure_schema(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, role_title, company_hint, before_score, after_score, model_used, created_at
                    FROM tailored_applications
                    ORDER BY created_at DESC
                    LIMIT 50
                    """
                )
                rows = cur.fetchall()
        return [
            SavedApplicationSummary(
                id=r["id"],
                role_title=r["role_title"],
                company_hint=r["company_hint"],
                before_score=r["before_score"],
                after_score=r["after_score"],
                model_used=r["model_used"],
                created_at=r["created_at"].isoformat(),
            )
            for r in rows
        ]

    def get_application(self, app_id: str) -> Optional[SavedApplicationRecord]:
        with self._connect() as conn:
            self._ensure_schema(conn)
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM tailored_applications WHERE id = %s",
                    (app_id,),
                )
                row = cur.fetchone()
        if not row:
            return None
        return SavedApplicationRecord(
            id=row["id"],
            role_title=row["role_title"],
            company_hint=row["company_hint"],
            before_score=row["before_score"],
            after_score=row["after_score"],
            model_used=row["model_used"],
            created_at=row["created_at"].isoformat(),
            job_description=row["job_description"],
            base_profile=CandidateProfile.model_validate(row["base_profile_json"]),
            tailor_response=TailorResumeResponse.model_validate(
                row["tailor_response_json"]
            ),
        )

    def delete_application(self, app_id: str) -> bool:
        with self._connect() as conn:
            self._ensure_schema(conn)
            with conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM tailored_applications WHERE id = %s", (app_id,)
                )
                deleted = cur.rowcount > 0
            conn.commit()
        return deleted
