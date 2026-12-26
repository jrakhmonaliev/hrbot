# HR Bot & Telegram Mini App

Recruitment bot and Telegram Mini App built for **Intellect_uz** and **Sirius Education** (5 branches across Fergana and Kokand).

Supports Uzbek and Russian, two application modes (Telegram Mini App and step-by-step chat), in-browser voice recording, branch-scoped HR roles, and Excel export.

## Stack

- **Bot:** Python 3.12, `aiogram 3`
- **Web / Mini App:** `FastAPI`, `Uvicorn`, vanilla HTML/CSS/JS
- **Storage:** `SQLite` (`aiosqlite`), local voice file storage
- **Export:** `openpyxl`

## Features

- **Applicant flow:** 4-step Telegram Mini App with localStorage auto-save, Telegram contact sharing, date validation, and a 1-minute voice recorder. Falls back to a chat-based FSM survey when switched to chat mode.
- **Role-based HR access:**
  - Regular users only see `/start` and `/lang`.
  - Owners (`HR_ADMIN_IDS`) can toggle `/mode`, generate one-time branch invite links via `/access`, and manage all 5 branches.
  - Branch HRs are isolated to their assigned branch in both Telegram `/admin` and the `/hr` Mini App.
- **HR Mini App (`/hr`):** HMAC-SHA256 verified Telegram `initData` auto-login, branch/status filtering, search, inline voice playback, internal HR notes, status notifications back to applicants, and `.xlsx` export.

## Run Locally

```bash
cp .env.example .env
uv sync
uv run python main.py
```

For web-only preview without a Telegram token:

```bash
uv run python main.py --web-only
```

- Applicant Mini App: `http://localhost:8000/`
- HR Dashboard: `http://localhost:8000/hr`

## Tests

```bash
uv run pytest
```

## Deploy

Includes `Dockerfile` and `railway.json`. Mount a persistent volume at `/app/data`, set `BOT_TOKEN`, `HR_ADMIN_IDS`, and `HR_DASHBOARD_PASSWORD` (Railway's `PORT` and `RAILWAY_PUBLIC_DOMAIN` are picked up automatically).
