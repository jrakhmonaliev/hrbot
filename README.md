# Intellect Uz & Sirius — HR Telegram Bot, Mini App & HR Dashboard

A complete bilingual (**Uzbek / Russian**) HR recruitment platform built with Python (`aiogram 3`, `FastAPI`, `aiosqlite`, `openpyxl`) for **Intellect Uz** learning centers and **Sirius** schools.

## Highlights

### 1. Live Mode Switch (`Modern` / `Traditional` / `Both`)
HR can switch how candidates apply at any time — right inside Telegram (`/admin` → **⚙️ Rejim**) or from the **Web HR Dashboard** (`/hr`) — with zero restart:
- **✨ Modern (Telegram Mini App)**: Fast, card-based web form with auto-save, tap-to-select chips, one-tap Telegram phone sharing, and an in-app voice recorder. Also works as a standalone website!
- **💬 Traditional (Chat Bot)**: Step-by-step survey inside Telegram chat with quick-reply buttons, progress bar, and Back/Cancel controls.
- **🔀 Both**: Applicants choose whichever method they prefer.

### 2. Branch-Adaptive 22-Step Survey (5 Branches)
- 🏫 Sirius Edu City (maktab)
- 🏫 Sirius Intellect School (maktab)
- 🎓 Intellect_uz (o'quv markaz — Farg'ona shahar)
- 🎓 Intellect_uz (o'quv markaz — Farg'ona Tarona ko'chasi filiali)
- 🎓 Intellect_uz (o'quv markaz — Qo'qon filiali)

Positions and questions automatically adapt to the chosen branch (Schools vs. Learning Centers).

### 3. HR Sorting & Management (3-in-1 Synced Workflow)
- **Telegram HR Group Alerts**: Formatted application cards + voice message replied directly underneath, with inline status buttons (`👀 Ko'rildi`, `📞 Suhbat`, `⭐ Zaxira`, `✅ Qabul`, `❌ Rad etish`).
- **Web HR Dashboard (`/hr`)**: Search, filter by branch & status, listen to voice messages inline, write private HR notes, update statuses (synced with Telegram), and toggle Modern/Chat mode.
- **One-Click Excel Export (`.xlsx`)**: Available both in `/admin` and on `/hr`.

---

## Quick Preview (No Telegram Token Needed!)

Run the Mini App and Web HR Dashboard locally right away:
```bash
uv run python main.py --web-only
```
Then open:
- **Mini App / Website**: http://localhost:8000/
- **Web HR Dashboard**: http://localhost:8000/hr *(default password: `intellect2026`)*

---

## Full Setup (Telegram Bot + Mini App + HR Dashboard)

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Set in `.env`:
   - `BOT_TOKEN` — from [@BotFather](https://t.me/BotFather)
   - `HR_ADMIN_IDS` — comma-separated Telegram User IDs of HR admins
   - `HR_GROUP_ID` — your HR Telegram group ID (add the bot to the group and run `/chatid`)
   - `WEBAPP_URL` — your public HTTPS URL (e.g. `https://hr.intellect-uz.com`, or an `ngrok` HTTPS URL while testing)
   - `HR_DASHBOARD_PASSWORD` — password for `/hr`
3. Start everything together:
   ```bash
   uv run python main.py
   ```
