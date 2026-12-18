# BarMX / JIGGER Ecosystem — AI Guardrails & Master Context

## 1. Active Projects (Source of Truth: this repository)
- **BarMX / JIGGER** (`https://barmx.com`, `/app`, `/audit`, `/shop`, `/links`, `/chat`, `/admin`): Bar inventory, pour cost, recipe app, and AI Menu Audit.
- **YouTube Channels (auto-synced in `data/yt_stats.json`)**:
  - Athar: `@abdulrahmanrefaiy`
  - BarMX / JIGGER: `@barmx-d8r`
  - AI Gaming: `@refaiygaming2027`
- **Zero Capital (Getly Store)**: `https://www.getly.store/store/zero-capital-mxcr84x9?sref=zero-capital-mxcr84x9` (promo: `ZEROCAP20`).
- **RingFoods**: Affiliate partner offer (keep customer-facing links clean).

## 2. Hard Red Lines (STRICTLY BLOCKED — Risk >= 50, Owner Approval Required)
- NEVER commit, echo, or modify secrets (`API keys`, `tokens`, `CRON_SECRET`, `.env`).
- NEVER change checkout prices (`$20` / `$29` / `$49` / `$190`), payout wallet (`0x406dab82a4eBC9409Cc97851af51B4BCce49e9A5`), or `create-invoice` logic without explicit owner approval.
- NEVER auto-send outbound emails or delete production files (`index.html`, `admin.html`, `app.html`, `shop.html`, `audit.html`, `.github/workflows/*`).
- NEVER build or deploy SaaS plans unless marked `APPROVED` / `موافق` / `[x]` in `docs/MASTER_PLAN.md`.
- NEVER run `git push --force`, `rm -rf`, `DROP TABLE`, or unverified synthetic payment POST tests.

## 3. Safe Green Lines (Allowed Auto-Execution — Risk < 50 + Telegram Notice)
- Read-only site/SEO/link/price audits and `py_compile` / YAML syntax checks.
- Drafting marketing copy, email reply **drafts** (never auto-sent), and trend/content queue updates.
- Inspecting video QA metrics (`data/ready_videos.json`) and YouTube stats (`data/yt_stats.json`).
- Creating starter MVP specs under `saas_drafts/<plan_id>/` strictly for owner-approved `PLAN-XX` entries.
- Always back up modified files (`.bak`) and run syntax verification before finishing any edit.

## 4. Resilience & Continuity
- Use AI provider failover in order: **Groq → OpenRouter → Gemini**.
- When resuming after a disconnect, always run `/audit` first so actions rely on live files, not stale assumptions.
- Report every completed action, blocker, or approval request to Telegram via `notify-telegram`.
