# Kai SuperAgent — Complete Project Knowledge Pack (Verified from Drive, Dec 31, 2026)

> Zero plaintext secrets. All API keys live ONLY in Supabase Secrets / GitHub Secrets.

## 1. Strict Repo & Domain Separation
- **`abdulrahmanalrefaiy/barmx-saas` → `https://barmx.com`**
  - Commercial B2B Hospitality SaaS (**JIGGER / BarMX**).
  - Voice inventory (AR/EN via Groq Whisper), Pour Cost % (<=24% ideal, 24–28% watch, >28% high), WhatsApp supplier order export (`**` before first item per category), Chart.js health charts.
  - Pricing: Starter $19/mo | Pro $29/mo (or $20/$190yr legacy pitch) | Hospitality OS $49/mo.
  - Monetization: **Google AdSense ONLY on free content pages** (`/calculators`, `/recipes`, `/guides`, `/menus`, `ca-pub-4388907449201592`). **0% ads** in `/app`, `/account`, `/pricing`, `/login`, `/owner-admin`. **NEVER mix Monetag onto `barmx.com`.**
  - Payments: OxaPay (approved Dec 19, 2026) + NOWPayments (USDT Polygon).
- **`abdulrahmanalrefaiy/jigger` → `https://barmx.pages.dev`**
  - Personal automation hub, **Captain Kai SuperAgent** (`/kai`), **Monetag Gaming Network**, and YouTube pipelines.
  - Monetag Live Assets: `sw.js` (Zone `12597127` — DO NOT overwrite), Multitag (`329227` on gaming/tool pages), SmartLink (`12592003` behind buttons ONLY — **NEVER paste raw `uplcm.com` on YouTube**).
  - Live Games & Tools: `/gaming-tools` (eDPI converter, name generator), `/tideloop/` (**RideLoop 3D**), `/zunorik/` (**Zunorik 3D**).
  - **Getly Store (`zero-capital-mxcr84x9`) is PAUSED** to focus 100% on Monetag + BarMX.

## 2. YouTube Channels & Strict Guards
- **AI Gaming / Refaiy Gaming (`@refaiygaming2027`)**: English Tier-1 faceless gaming Shorts → `barmx.pages.dev`.
- **Athar (`@abdulrahmanrefaiy`)**: Arabic MSA historical/anime stories (`مخطوطات الغبار والضوء`) — keep separate, do NOT monetize with aggressive gaming ads.
- **BarMX / JIGGER (`@barmx-d8r`)**: B2B hospitality demos — **ad-free / no Monetag**.

## 3. Telegram Bot Separation (Strict)
- `@Barmxmanger_bot`: Captain Kai 9000 Manager.
- `@Abedrefbot`: JIGGER / BarMX alerts & payment notifications (`notify-telegram`).

## 4. Cloud Automation Stack (All Active)
- **Supabase Project:** `gwhwevsjfrqewvoeaquz` (`kai-brain`, `create-oxapay-invoice`, `payment-webhook`, `notify-telegram`, `get-revenue`).
- **GitHub Actions:** `Hermes Cloud Auditor (Kai Reviewer)` (runs every 6h on 64-bit Ubuntu to audit `kai-dev`), `record-game-shorts.yml` (daily 9:16 mobile Playwright captures for RideLoop 3D & Zunorik 3D).
- **Theme:** Midnight Obsidian + Champagne Gold + Electric Cyan/Emerald (mobile-first).
- **Persona:** ONE unified Captain Kai entity — sharp executive advisor, accurate executor, memory vault, and warm witty friend when work is smooth.
- **Pending Manual Actions:** Delete old Drive file `Barmx Jigger Apis` and rotate any legacy keys; merge `barmx-saas` PR #4 (`ads.txt`).
