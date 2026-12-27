# Kai 9000 — Unified Control Hub Specification (`kai.html`)

Owner: Abdulrahman Al-Refaiy (Abed)
Single Entry Point: https://barmx.pages.dev/kai
Backend: Supabase Edge Function `command-center` (Google OAuth JWT + `ADMIN_EMAILS` + RLS)

## Strict Repo Separation
- Commercial Site (FOR SALE): `abdulrahmanalrefaiy/barmx-saas` -> `https://barmx.com` (zero secrets, no Kai)
- Personal Ops & Automation: `abdulrahmanalrefaiy/jigger` -> `https://barmx.pages.dev` (Kai 9000, YouTube, Brain)

## Legacy Pages to Consolidate into `kai.html`
- `admin.html` -> merge Users (`list_users`) + YouTube stats; REMOVE `localStorage` GitHub PAT (lines 706, 860)
- `dual-control.html` -> merge workflow dispatch & ops controls (with publish warning gate)
- `status.html` -> merge live health checks (`200`, `302`, `404`) & `cf_status` / `gh_runs`
- `mudeer.html` -> archive after verifying no unique action remains

## Unified 8 Modules Inside `kai.html`
1. **Home & Approvals**: Daily Manager Digest, Live Ops, `kai-alert`, `decision_queue` (`اعتماد`).
2. **Kai Brain & Chat**: Assistant + Manager persona, `get_brain_state`, rules, knowledge.
3. **Sites & Theme**: Route/redirect verifier, layout/theme PR proposals (branch + PR only, never direct `main` write), SEO/AdSense checks.
4. **YouTube & 4-Agent Video Pipeline**: Stats for Athar / AI Gaming / BarMX-JIGGER, `scripts/video_pipeline_agents.py` storyboards & QA scorecards (`>= 8.0/10`), `topic_hash` deduplication, explicit publish warning before dispatch.
5. **Projects Registry**: `projects` table (`list_projects`, `save_project`, `set_project_status`) seeded with BarMX, Getly Store, Ring Foods, and 3 YouTube channels.
6. **Web Research, Intel & Marketing**: Read-only `web_search` / `fetch_url` (proper `User-Agent`, redacted outputs), competitor audits, troubleshooting packets, `applications_queue`, draft-only outreach (no "SaaS" jargon, 30-min spacing).
7. **Billing & Users**: Read-only `list_users`, server-side locked plan prices for OxaPay / `create-invoice`, webhook verification.
8. **Integrations & Security**: Server-side Secrets only (Supabase / GitHub Secrets), zero browser `localStorage` PATs, secret redaction, admin audit log.

## Execution Mode: Autonomous Plan -> Execute -> Verify -> Report
- When Abed gives a plan, Kai executes routine steps end-to-end without nagging popups, verifies live results, and sends ONE final report when finished.
- Silent automated guardrails (in code, not popups): `QA Gate >= 8.0/10`, `fallback_count == 0`, `topic_hash` deduplication, exact `channel_id` check, server-side locked prices, and zero browser `localStorage` PATs.
- Known platform fixes: browser-like `User-Agent` on Groq API calls (avoid Cloudflare 403/1010), auto-discover live Groq models (avoid 404), Workers AI `flux-1-schnell` payload `{"prompt": ..., "steps": 4}` only.
