from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import aiosqlite


class Database:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._conn: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = await aiosqlite.connect(self.db_path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.execute("PRAGMA journal_mode=WAL;")
        await self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL DEFAULT 0,
                username TEXT,
                language TEXT NOT NULL DEFAULT 'uz',
                branch_id TEXT NOT NULL,
                position TEXT NOT NULL,
                full_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                answers_json TEXT NOT NULL,
                voice_file_id TEXT,
                voice_local_path TEXT,
                voice_duration INTEGER DEFAULT 0,
                photo_file_id TEXT,
                photo_local_path TEXT,
                source TEXT NOT NULL DEFAULT 'chat',
                status TEXT NOT NULL DEFAULT 'new',
                hr_notes TEXT NOT NULL DEFAULT '',
                reviewed_by TEXT,
                hr_chat_id INTEGER,
                hr_message_id INTEGER,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        await self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS bot_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        await self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS hr_members (
                user_id INTEGER PRIMARY KEY,
                full_name TEXT NOT NULL DEFAULT '',
                username TEXT,
                branch_id TEXT NOT NULL,
                added_by INTEGER,
                created_at TEXT NOT NULL
            )
            """
        )
        await self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS hr_invites (
                token TEXT PRIMARY KEY,
                branch_id TEXT NOT NULL,
                created_by INTEGER NOT NULL,
                used_by INTEGER,
                used_at TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        await self._conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_applications_branch ON applications(branch_id);"
        )
        await self._conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_applications_status ON applications(status);"
        )

        cursor = await self._conn.execute("PRAGMA table_info(applications)")
        existing_cols = {row["name"] for row in await cursor.fetchall()}
        migrations = [
            ("voice_local_path", "ALTER TABLE applications ADD COLUMN voice_local_path TEXT"),
            ("photo_file_id", "ALTER TABLE applications ADD COLUMN photo_file_id TEXT"),
            ("photo_local_path", "ALTER TABLE applications ADD COLUMN photo_local_path TEXT"),
            ("source", "ALTER TABLE applications ADD COLUMN source TEXT NOT NULL DEFAULT 'chat'"),
            ("hr_notes", "ALTER TABLE applications ADD COLUMN hr_notes TEXT NOT NULL DEFAULT ''"),
        ]
        for col_name, ddl in migrations:
            if col_name not in existing_cols:
                await self._conn.execute(ddl)

        await self._conn.commit()

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    @property
    def conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError("Database is not connected")
        return self._conn

    @staticmethod
    def _row_to_dict(row: aiosqlite.Row) -> dict[str, Any]:
        d = dict(row)
        d["answers"] = json.loads(d.pop("answers_json"))
        return d

    async def get_setting(self, key: str, default: str = "") -> str:
        cursor = await self.conn.execute(
            "SELECT value FROM bot_settings WHERE key = ?",
            (key,),
        )
        row = await cursor.fetchone()
        return str(row["value"]) if row else default

    async def set_setting(self, key: str, value: str) -> None:
        await self.conn.execute(
            "INSERT INTO bot_settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        await self.conn.commit()

    async def add_hr_member(
        self,
        *,
        user_id: int,
        branch_id: str,
        full_name: str = "",
        username: str | None = None,
        added_by: int | None = None,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        await self.conn.execute(
            """
            INSERT INTO hr_members (user_id, full_name, username, branch_id, added_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                branch_id = excluded.branch_id,
                full_name = excluded.full_name,
                username = excluded.username
            """,
            (user_id, full_name, username, branch_id, added_by, now),
        )
        await self.conn.commit()

    async def get_hr_member(self, user_id: int) -> dict[str, Any] | None:
        cursor = await self.conn.execute(
            "SELECT * FROM hr_members WHERE user_id = ?",
            (user_id,),
        )
        row = await cursor.fetchone()
        return dict(row) if row else None

    async def list_hr_members(self) -> list[dict[str, Any]]:
        cursor = await self.conn.execute("SELECT * FROM hr_members ORDER BY created_at DESC")
        return [dict(r) for r in await cursor.fetchall()]

    async def remove_hr_member(self, user_id: int) -> None:
        await self.conn.execute("DELETE FROM hr_members WHERE user_id = ?", (user_id,))
        await self.conn.commit()

    async def create_hr_invite(self, *, token: str, branch_id: str, created_by: int) -> None:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        await self.conn.execute(
            """
            INSERT INTO hr_invites (token, branch_id, created_by, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (token, branch_id, created_by, now),
        )
        await self.conn.commit()

    async def consume_hr_invite(
        self,
        *,
        token: str,
        user_id: int,
        full_name: str,
        username: str | None,
    ) -> dict[str, Any] | None:
        cursor = await self.conn.execute(
            "SELECT * FROM hr_invites WHERE token = ? AND used_by IS NULL",
            (token,),
        )
        row = await cursor.fetchone()
        if not row:
            return None
        invite = dict(row)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        await self.conn.execute(
            "UPDATE hr_invites SET used_by = ?, used_at = ? WHERE token = ?",
            (user_id, now, token),
        )
        await self.add_hr_member(
            user_id=user_id,
            branch_id=invite["branch_id"],
            full_name=full_name,
            username=username,
            added_by=invite["created_by"],
        )
        return invite

    async def create_application(
        self,
        *,
        user_id: int,
        username: str | None,
        language: str,
        branch_id: str,
        answers: dict[str, Any],
        voice_file_id: str | None = None,
        voice_local_path: str | None = None,
        voice_duration: int = 0,
        photo_file_id: str | None = None,
        photo_local_path: str | None = None,
        source: str = "chat",
    ) -> int:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        cursor = await self.conn.execute(
            """
            INSERT INTO applications (
                user_id, username, language, branch_id, position, full_name, phone,
                answers_json, voice_file_id, voice_local_path, voice_duration,
                photo_file_id, photo_local_path,
                source, status, hr_notes, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'new', '', ?, ?)
            """,
            (
                user_id,
                username,
                language,
                branch_id,
                str(answers.get("position", "")),
                str(answers.get("full_name", "")),
                str(answers.get("phone", "")),
                json.dumps(answers, ensure_ascii=False),
                voice_file_id,
                voice_local_path,
                voice_duration,
                photo_file_id,
                photo_local_path,
                source,
                now,
                now,
            ),
        )
        await self.conn.commit()
        return int(cursor.lastrowid)

    async def set_hr_message_ref(self, app_id: int, chat_id: int, message_id: int) -> None:
        await self.conn.execute(
            "UPDATE applications SET hr_chat_id = ?, hr_message_id = ? WHERE id = ?",
            (chat_id, message_id, app_id),
        )
        await self.conn.commit()

    async def get_application(self, app_id: int) -> dict[str, Any] | None:
        cursor = await self.conn.execute(
            "SELECT * FROM applications WHERE id = ?",
            (app_id,),
        )
        row = await cursor.fetchone()
        return self._row_to_dict(row) if row else None

    async def update_status(self, app_id: int, status: str, reviewed_by: str) -> dict[str, Any] | None:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        await self.conn.execute(
            "UPDATE applications SET status = ?, reviewed_by = ?, updated_at = ? WHERE id = ?",
            (status, reviewed_by, now, app_id),
        )
        await self.conn.commit()
        return await self.get_application(app_id)

    async def update_application(
        self,
        app_id: int,
        *,
        status: str | None = None,
        hr_notes: str | None = None,
        reviewed_by: str | None = None,
    ) -> dict[str, Any] | None:
        updates: list[str] = []
        params: list[Any] = []
        if status is not None:
            updates.append("status = ?")
            params.append(status)
        if hr_notes is not None:
            updates.append("hr_notes = ?")
            params.append(hr_notes)
        if reviewed_by is not None:
            updates.append("reviewed_by = ?")
            params.append(reviewed_by)
        if not updates:
            return await self.get_application(app_id)

        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        updates.append("updated_at = ?")
        params.append(now)
        params.append(app_id)

        await self.conn.execute(
            f"UPDATE applications SET {', '.join(updates)} WHERE id = ?",
            params,
        )
        await self.conn.commit()
        return await self.get_application(app_id)

    async def list_applications(
        self,
        *,
        branch_id: str | None = None,
        status: str | None = None,
        search: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if branch_id:
            clauses.append("branch_id = ?")
            params.append(branch_id)
        if status:
            clauses.append("status = ?")
            params.append(status)
        if search and search.strip():
            q = f"%{search.strip()}%"
            clauses.append("(full_name LIKE ? OR phone LIKE ? OR position LIKE ? OR username LIKE ?)")
            params.extend([q, q, q, q])

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        query = f"SELECT * FROM applications {where} ORDER BY id DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        cursor = await self.conn.execute(query, params)
        rows = await cursor.fetchall()
        return [self._row_to_dict(r) for r in rows]

    async def get_all_for_export(
        self,
        branch_id: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if branch_id:
            clauses.append("branch_id = ?")
            params.append(branch_id)
        if status:
            clauses.append("status = ?")
            params.append(status)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        cursor = await self.conn.execute(
            f"SELECT * FROM applications {where} ORDER BY id DESC",
            params,
        )
        rows = await cursor.fetchall()
        return [self._row_to_dict(r) for r in rows]

    async def get_stats(self, branch_id: str | None = None) -> dict[str, Any]:
        where = "WHERE branch_id = ?" if branch_id else ""
        params: tuple[Any, ...] = (branch_id,) if branch_id else ()

        cursor = await self.conn.execute(f"SELECT COUNT(*) FROM applications {where}", params)
        total = (await cursor.fetchone())[0]

        by_status: dict[str, int] = {}
        cursor = await self.conn.execute(
            f"SELECT status, COUNT(*) as cnt FROM applications {where} GROUP BY status",
            params,
        )
        for row in await cursor.fetchall():
            by_status[row["status"]] = row["cnt"]

        by_branch: dict[str, int] = {}
        cursor = await self.conn.execute(
            f"SELECT branch_id, COUNT(*) as cnt FROM applications {where} GROUP BY branch_id",
            params,
        )
        for row in await cursor.fetchall():
            by_branch[row["branch_id"]] = row["cnt"]

        today_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        if branch_id:
            cursor = await self.conn.execute(
                "SELECT COUNT(*) FROM applications WHERE branch_id = ? AND created_at LIKE ?",
                (branch_id, f"{today_prefix}%"),
            )
        else:
            cursor = await self.conn.execute(
                "SELECT COUNT(*) FROM applications WHERE created_at LIKE ?",
                (f"{today_prefix}%",),
            )
        today_count = (await cursor.fetchone())[0]

        return {
            "total": total,
            "today": today_count,
            "by_status": by_status,
            "by_branch": by_branch,
        }
