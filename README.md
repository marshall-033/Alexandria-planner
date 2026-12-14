<p align="center">
  <img src="docs/logo/final/alexandria-planner-logo-192.png" width="96" alt="Alexandria Planner logo">
</p>

<h1 align="center">Alexandria Planner</h1>

<p align="center">
  Sticky notes from employees to managers, sorted by the Eisenhower matrix.<br>
  Self-hosted, open source, with your own Telegram bot.
</p>

<p align="center">
  <b>English</b> · <a href="README.ru.md">Русский</a> ·
  <a href="https://github.com/marshall-033/alexandria-planner/actions"><img src="https://github.com/marshall-033/alexandria-planner/actions/workflows/ci.yml/badge.svg" alt="CI" align="center"></a>
</p>

![The manager's board: inbox on top, the four quadrants below](frontend/public/guide/en/img/10-board.webp)

## What it is

Most "to-do" tools assign work top-down. Alexandria Planner is the other direction: an employee writes a
short sticker to their manager (a question, a request, an idea, a problem), and the manager sorts it on
a board of four quadrants:

| | Urgent | Not urgent |
|---|---|---|
| **Important** | Urgent and important: do now | Important, not urgent: schedule |
| **Not important** | Urgent, not important: delegate | Not urgent, not important: eliminate |

Every sticker then has a clear life: asked for details, delegated, snoozed, resolved with an answer, and
confirmed by the author. Nothing gets lost in chats and nobody has to ask "did you see my message?".

## Features

- **Paper-like board** with drag and drop, inbox, and an opened-sticker view with history, comments and files.
- **Full sticker lifecycle**: ask, delegate, snooze, resolve (approved / declined / done / FYI), reject, reopen.
- **Deadlines that escalate**: an overdue sticker becomes more urgent on its own.
- **Telegram bot, your own**: notifications with buttons, a main menu, writing stickers to a manager,
  team or colleague, Done / Not done right from the chat, `/stiker` in a group chat.
- **Backup route to Telegram through WireGuard** for servers where Telegram is blocked: upload a `.conf`
  in the admin panel; only Telegram traffic uses it. Shown only in the Russia, Belarus and CIS regions.
- **Statistics** with Excel export: per quadrant, per person, response times, author vs manager estimates.
- **Security**: mandatory 2FA (TOTP) for managers and admins, password rules, login throttling,
  sign-in log, httpOnly sessions.
- **17 languages and 27 regions**: English, Russian, Ukrainian, Belarusian, Kazakh, Georgian, German, Czech, Polish,
  French, Spanish, Portuguese, Italian, Turkish, Chinese, Japanese, Korean. The region chosen on first launch orders
  languages and time zones, sets the public holiday calendar and date formats (12-hour clock in the USA and Canada).
- **Public holidays** by country and state: a warning for deadlines on a holiday, "working days" repeats skip them.
- **Company directory sign-in** (Active Directory / LDAP): people use their work login; accounts are created on first sign-in.
- **Stickers from other systems and mail**: a secret address per system (monitoring, website forms, scripts)
  and an IMAP mailbox; a letter counts as a colleague's only when your mail server confirms the sender (DKIM / DMARC).
- **Ctrl+K search**, a **weekly review** of stale stickers, **reminders to delegates** and a "Waiting on others" counter.
- **Import** from Trello (JSON), Todoist (CSV) or any CSV table; **backup and restore** of everything in one .zip
  from the admin panel (also moves an install between SQLite and PostgreSQL).
- **Optional AI helper** (Ollama, LM Studio or any OpenAI-compatible API): suggests a quadrant and deadline,
  summarizes long discussions. Off until an administrator connects a model.
- **Updates without downtime**: stable and beta channels on one database, per user or team.
- **Team or diary**: on first launch choose a personal diary for one person; it can grow into a team later.
- **Sort one by one, calendar, time off**: sort the inbox with keys 1–4, see deadlines in your phone calendar (ICS), a deputy gets new stickers while you are away.
- **Light**: one app container plus PostgreSQL, the whole stack idles under 512 MB RAM. amd64 and arm64.
- **Phone-ready**: responsive PWA, browser push notifications, "Share → Planner" from any app on Android.

<table>
  <tr>
    <td><img src="frontend/public/guide/en/img/12-sheet.webp" alt="An opened sticker"></td>
    <td><img src="frontend/public/guide/en/img/21-stats.webp" alt="Statistics"></td>
  </tr>
  <tr>
    <td><img src="frontend/public/guide/en/img/33-admin-telegram.webp" alt="Telegram settings"></td>
    <td><img src="frontend/public/guide/en/img/11-board-dark.webp" alt="Dark theme"></td>
  </tr>
</table>

## Install

You need Docker with Compose v2. One command on a Linux server:

```sh
curl -fsSL https://raw.githubusercontent.com/marshall-033/Alexandria-planner/main/install.sh | sh
```

It creates `./alexandria-planner` with `docker-compose.yml` and a `.env` holding a fresh database password
(readable only by you), pulls the images and starts the stack. Run it again in the same folder to update.
Options: `PLANNER_DIR`, `PLANNER_PORT` (default 8000), `PLANNER_BASE_URL`. Or by hand:

```sh
mkdir alexandria-planner && cd alexandria-planner
curl -fsSLO https://raw.githubusercontent.com/marshall-033/alexandria-planner/main/docker-compose.yml
curl -fsSL https://raw.githubusercontent.com/marshall-033/alexandria-planner/main/.env.example -o .env
# edit .env: POSTGRES_PASSWORD (openssl rand -hex 24) and PLANNER_BASE_URL
docker compose up -d
```

Open `http://<server>:8000` (or your `PLANNER_BASE_URL`). A short intro plays (it can be skipped), then the first-run wizard
asks for the region, the interface language and the mode (team or diary), creates the team and the administrator and asks
to set up 2FA. Tick "Start with an example" to try everything on fictional colleagues. There are no default passwords.

**Synology NAS**: use [`deploy/synology/compose.yaml`](deploy/synology/compose.yaml) as a Container Manager
project; the comments at the top of the file list the steps.

**HTTPS**: put the app behind your reverse proxy (Synology DSM, nginx, Traefik, Caddy) and set
`PLANNER_BASE_URL=https://…`. Session cookies become `Secure` automatically; `X-Forwarded-*` headers are honoured.

### Settings

All settings are environment variables with the `PLANNER_` prefix:

| Variable | Default | Meaning |
|---|---|---|
| `PLANNER_BASE_URL` | `http://localhost:8000` | Public address, used in links and for secure cookies |
| `PLANNER_DATABASE_URL` | set by compose | PostgreSQL connection |
| `PLANNER_FORWARDED_ALLOW_IPS` | private networks | Proxies whose `X-Forwarded-*` are trusted; set your proxy's address |
| `PLANNER_IP_MAX_FAILURES` | `20` | Failed sign-ins from one IP per 15 min before it is paused |
| `PLANNER_API_DOCS` | `false` | Expose `/api/docs` (API schema) |
| `PLANNER_SESSION_DAYS` | `14` | Session lifetime |
| `PLANNER_LOGIN_MAX_ATTEMPTS` | `5` | Failed logins before a temporary lock |
| `PLANNER_PASSWORD_MIN_LENGTH` | `10` | Minimum password length |
| `PLANNER_BACKUP_KEEP` | `10` | Database backups kept before migrations |
| `PLANNER_UPDATE_CHECK` | `true` | Check GitHub releases for updates (disable in air-gapped installs) |
| `PLANNER_UPDATE_REPO` | `marshall-033/Alexandria-planner` | Repository to check for releases |
| `PLANNER_UPDATE_CHECK_HOURS` | `6` | Hours between automatic update checks |
| `PLANNER_UPDATER_DIR` | `/updater` | Shared directory for app ↔ updater request/status/heartbeat files |
| `PLANNER_DEMO` | `false` | Public demo: a made-up company that starts over, shared sign-in shown on the login page, outside-reaching settings locked |
| `PLANNER_DEMO_RESET_HOURS` | `24` | How often the public demo starts over |

### Telegram

Create a bot with [@BotFather](https://t.me/BotFather) and paste its token in **Administration → Telegram**.
Messages go straight between your server and Telegram; nothing passes through the author of the project.
Employees link their accounts in their profile.

If your server cannot reach Telegram, upload a WireGuard config (`.conf` or `.zip`) in the same section.
It runs inside the container in user space (no extra privileges) and is used only for Telegram:
as a fallback when the direct route fails, or always. AmneziaWG configs are not supported.

### Updating

```sh
docker compose pull && docker compose up -d
```

The database is backed up automatically before every migration (`/data/backups`).
To try a new version on a few people first, see [docs/updates.md](docs/updates.md) (stable / beta channels).

One-click updating from **Administration → Updates** is optional and uses a separate `updater` sidecar.
It has Docker socket access (host-root equivalent), so it is intentionally isolated from the app container.

```sh
mkdir -p updater
docker compose up -d updater app
```

With Synology `deploy/synology/compose.yaml`, create `./updater` with uid `1000`, and copy
`deploy/updater/updater.sh` next to `compose.yaml` as `./updater.sh` before starting the project.

## User guide

A step-by-step illustrated guide for employees, managers and administrators is built into the app
(**Profile → User guide**) and lives in [`frontend/public/guide`](frontend/public/guide) in all seven languages.

## Development

```sh
# backend: Python 3.12, uv
cd backend && uv sync && uv run pytest
# PLANNER_TEST_DATABASE_URL=postgresql+asyncpg://… runs the tests on PostgreSQL
# frontend: Node 20+, npm 10+
cd frontend && npm ci && npm run dev
```

Stack: FastAPI, SQLAlchemy 2 + Alembic, PostgreSQL 16; React + Vite + TypeScript, dnd-kit, TanStack Query.
The product specification (in Russian) is in [docs/SPEC.md](docs/SPEC.md).
The guide screenshots are generated from a running instance with fictional people: [docs/guide-tools](docs/guide-tools).

## Security

Please report vulnerabilities privately, see [SECURITY.md](SECURITY.md).

Before you open the app to the internet:

- **Finish the first-run wizard first.** Until it is done, whoever opens the page first becomes the administrator.
- **Serve it over HTTPS only**, through a reverse proxy; do not publish port 8000 to the internet directly.
- Keep `.env` private and use a long random `POSTGRES_PASSWORD`. The database port is not published by default; keep it so.
- Update regularly: `docker compose pull && docker compose up -d`.
- **Backups** downloaded from Administration → Backup contain everything, password hashes included: store them off the server.
- **Mail integration**: use a separate mailbox. A letter is attributed to a colleague only when your mail server's
  `Authentication-Results` header shows DMARC or DKIM passing for the sender's domain; otherwise it comes from a separate sender.
- **AI helper** with an external service sends the text of the sticker someone asks about to that service; use a local model
  (Ollama, LM Studio) to keep everything inside your network.

## Author

Made by [marshall-033](https://github.com/marshall-033) · Telegram [@marshall033](https://t.me/marshall033)

Alexandria Planner is the author's own project, shared with everyone: the code is free under the [MIT License](LICENSE).
The name and logo belong to the author and are not part of that license, see [TRADEMARKS.md](TRADEMARKS.md).
