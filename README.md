# HR Bot & Telegram Mini App

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![aiogram](https://img.shields.io/badge/aiogram-3.x-2CA5E0?style=flat-square&logo=telegram&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat-square&logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-WAL-003B57?style=flat-square&logo=sqlite&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Railway-2496ED?style=flat-square&logo=docker&logoColor=white)

A hiring platform built for **Intellect_uz** and **Sirius Education**, running across 5 school and learning-center branches in Fergana and Kokand.

Candidates apply right inside Telegram (in Uzbek or Russian) using either a 4-step Mini App or a fallback chat survey, complete with photo upload and a 1-minute voice introduction. Branch HR managers review applicants, listen to voice notes, update statuses, and export spreadsheets from a branch-scoped HR dashboard.

---

## Preview

<table>
  <tr>
    <td width="34%" valign="top">
      <strong>Applicant Mini App (<code>/</code>)</strong><br />
      <img src="docs/miniapp-preview.png" alt="Applicant Mini App" width="100%" />
    </td>
    <td width="66%" valign="top">
      <strong>HR Dashboard (<code>/hr</code>)</strong><br />
      <img src="docs/hr-dashboard-preview.png" alt="HR Dashboard" width="100%" />
    </td>
  </tr>
</table>

---

## How It Works

Both the Telegram bot (`aiogram 3`) and the web server (`FastAPI` + `Uvicorn`) run inside a single `asyncio` process sharing one `aiosqlite` database in WAL mode.

```mermaid
flowchart LR
    Applicant["Applicant in Telegram"] --> Mode{"Active Mode"}
    Mode -- "Mini App" --> WebForm["4-Step Mini App (/)"]
    Mode -- "Chat" --> ChatFSM["Chat Survey FSM"]
    WebForm --> API["FastAPI Backend"]
    ChatFSM --> Bot["aiogram 3 Bot"]
    API --> DB[("SQLite + Media Files")]
    Bot --> DB
    API --> Notify["Branch HR Group + Applicant DM"]
    Bot --> Notify
    HR["Branch HR / Owner"] --> Panel["HR Dashboard (/hr) & /admin"]
    Panel --> API
    Panel --> Excel["Excel Export (.xlsx)"]
```

---

## Key Features

- **Dual application modes** — Owners can switch live between the **Mini App** and **step-by-step chat** (`/mode` or dashboard toggle).
- **4-step bilingual Mini App (`UZ` / `RU`)** — Auto-saves drafts to `localStorage`, supports one-tap Telegram phone sharing, validates dates, captures a portrait photo, and records up to 60 seconds of voice directly in the browser (`MediaRecorder` API).
- **Branch-isolated HR access** —
  - Regular users only see `/start` and `/lang`.
  - Owners (`HR_ADMIN_IDS`) manage all 5 branches, switch modes, and generate one-time `/start=hr_invite_<token>` links via `/access`.
  - Branch HRs are strictly scoped to their assigned branch in both Telegram `/admin` and the `/hr` Mini App.
- **Zero-password Telegram login** — Opening `/hr` inside Telegram verifies `initData` with HMAC-SHA256 and issues a signed session token automatically; desktop browsers fall back to password login.
- **End-to-end hiring workflow** — Real-time branch group alerts, inline audio playback and photo preview, internal HR notes, automatic status DMs back to candidates (`interview`, `hired`, `rejected`), and formatted `.xlsx` exports.

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| Telegram Bot | Python 3.12, `aiogram 3`, scoped `BotCommand` menus |
| Web / API | `FastAPI`, `Uvicorn`, vanilla HTML/CSS/JS (zero build step) |
| Database & Media | `SQLite` (`aiosqlite`, WAL mode), local disk for voice & photo uploads |
| Export & Config | `openpyxl`, `pydantic-settings`, `uv` |
| Deployment | `Dockerfile`, `railway.json` |

---

## Project Structure

```text
hr_bot/
├── main.py                # Single-process entrypoint (FastAPI + aiogram polling)
├── bot/
│   ├── config.py          # Branch definitions & Pydantic settings
│   ├── database.py        # Async SQLite schema, migrations, queries
│   ├── access.py          # Role checks & per-user Telegram command syncing
│   ├── survey.py          # 23-step survey definition, validators, card formatting
│   ├── keyboards.py       # Inline & reply keyboards for applicants and HR
│   ├── notifications.py   # Branch group dispatch & candidate status updates
│   ├── exporter.py        # Styled .xlsx workbook generator
│   ├── locales/           # Full Uzbek (uz.py) and Russian (ru.py) strings
│   └── handlers/          # start.py, survey.py, admin.py
├── web/
│   ├── app.py             # FastAPI routes, Telegram initData HMAC auth, media serving
│   └── static/            # miniapp.html, hr.html, logo.jpg
├── tests/
│   └── test_core.py       # End-to-end API, RBAC, invite, validator, and export tests
├── Dockerfile
└── railway.json
```

---

## Run Locally

```bash
cp .env.example .env
# Fill in BOT_TOKEN, HR_ADMIN_IDS, and HR_DASHBOARD_PASSWORD in .env

uv sync
uv run python main.py
```

To preview the web UI without a Telegram bot token:

```bash
uv run python main.py --web-only
```

- Applicant Mini App: `http://localhost:8000/`
- HR Dashboard: `http://localhost:8000/hr`

### Run Tests

```bash
uv run pytest
```

---

## Environment Variables

| Variable | Required | Description |
| --- | --- | --- |
| `BOT_TOKEN` | Yes | Telegram bot token from `@BotFather` |
| `HR_ADMIN_IDS` | Yes | Comma-separated Telegram user IDs for Owner access |
| `HR_DASHBOARD_PASSWORD` | Yes | Password for desktop `/hr` login and session signing |
| `WEBAPP_URL` | No | Public HTTPS URL for Mini App buttons (auto-detected on Railway via `RAILWAY_PUBLIC_DOMAIN`) |
| `HR_GROUP_ID` | No | Default Telegram group ID for incoming applications |
| `HR_GROUP_<BRANCH>` | No | Optional per-branch Telegram group overrides (see `.env.example`) |
| `DEFAULT_APPLICATION_MODE` | No | `modern` (default) or `traditional` |
| `DB_PATH` | No | SQLite file path (default: `data/hr_bot.db`) |
| `UPLOADS_DIR` / `PHOTOS_DIR` | No | Local folders for voice notes and photos |
| `NOTIFY_APPLICANT_ON_STATUS_CHANGE` | No | `true` (default) to DM applicants when moved to interview/hired/rejected |

---

## Deploy on Railway

1. Connect this repository to a Railway project (the included `Dockerfile` and `railway.json` are picked up automatically).
2. Add a persistent **Volume** mounted at `/app/data` so the SQLite database, voice messages, and photos survive redeploys.
3. Generate a public domain under **Settings → Networking** (`RAILWAY_PUBLIC_DOMAIN` is automatically used for Mini App links).
4. Set `BOT_TOKEN`, `HR_ADMIN_IDS`, and `HR_DASHBOARD_PASSWORD` in **Variables**.
