# Kai Ops Cron — exact Beirut publish times

GitHub's scheduler drifts. On 2026-12-27 the JIGGER Reels slot configured for
16:00 UTC (18:00 Beirut) actually started at 20:15 UTC — 4h15m late. This
Worker replaces `schedule:` in every BarMX/JIGGER workflow with a Cloudflare
cron trigger that fires on the exact minute, in `Asia/Beirut` wall-clock time,
with DST handled automatically (UTC+2 winter, UTC+3 summer).

Nothing here writes to a repo. It only calls GitHub's `workflow_dispatch` API.

---

## 1. Create the KV namespace (dedupe guard)

```bash
cd worker
npx wrangler kv namespace create OPS_KV
```

Copy the returned `id` into `wrangler.toml` where it says
`REPLACE_WITH_KV_NAMESPACE_ID`.

## 2. Set the secrets

| Secret | Required | What it is | Where to get it |
|---|---|---|---|
| `GITHUB_TOKEN` | ✅ | Fine-grained PAT or classic PAT able to dispatch Actions in `abdulrahmanalrefaiy/jigger`. Classic needs the `repo` scope; fine-grained needs **Actions: Read and write** + **Contents: Read** on that repo. | GitHub → Settings → Developer settings → Personal access tokens |
| `OPS_TOKEN` | ✅ | Any long random string. Guards the manual `/?key=...` endpoint so the Worker is not a public trigger. | Generate: `openssl rand -hex 32` |
| `OPS_KV` | ✅ (binding, not a secret) | Dedupe marker per job per day. | step 1 above |

No other secrets are needed. The Worker never stores a YouTube, Supabase or
OxaPay credential — it only asks GitHub to start an existing workflow, and each
workflow keeps using its own GitHub Secrets.

```bash
npx wrangler secret put GITHUB_TOKEN
npx wrangler secret put OPS_TOKEN
```

## 3. Disable the old GitHub schedules (required — otherwise you publish twice)

The token used by Kai cannot push under `.github/workflows` (no `workflow`
scope), so this step is yours. One command:

```bash
cd ..                       # repo root
git apply worker/unschedule-schedules.patch
git commit -am "chore(ci): move schedules to Cloudflare Worker cron"
git push
```

That patch removes only the `schedule:` block from 15 workflows. Every one keeps
`workflow_dispatch`, so nothing becomes unrunnable.

Verify before pushing:

```bash
grep -rn "^  schedule:" .github/workflows/ || echo "no schedules left — good"
grep -rln "workflow_dispatch" .github/workflows/ | wc -l
```

## 4. Deploy the Worker

```bash
cd worker
npx wrangler deploy
```

Cloudflare registers `*/5 * * * *` automatically. Every 5 minutes the Worker
resolves the current Beirut time and dispatches only the jobs that are due.

## 5. Check it

```bash
# what the Worker thinks the time is, plus the full schedule table
curl -H "x-ops-token: $OPS_TOKEN" https://kai-ops-cron.<your-subdomain>.workers.dev/

# force one job now (does not wait for its slot)
curl -H "x-ops-token: $OPS_TOKEN" \
  "https://kai-ops-cron.<your-subdomain>.workers.dev/?key=jigger-reels-evening"
```

`wrangler tail` shows every tick with what it dispatched and what it skipped.

---

## Schedule map

Beirut times below are the winter values (UTC+2). In summer the Worker keeps the
same Beirut time automatically; only the underlying UTC instant shifts.

| Job key | Workflow | Beirut |
|---|---|---|
| jigger-reels-morning | `barmx-jigger-reels.yml` | 06:00 |
| jigger-reels-evening | `barmx-jigger-reels.yml` | 18:00 |
| athar-shorts-morning / afternoon / night | `athar-shorts.yml` | 11:00 / 17:00 / 23:00 |
| athar-story | `athar-daily-story.yml` | 20:00 |
| latte-art-morning / evening | `latte-art-shorts.yml` | 12:00 / 21:00 |
| viral-gaming | `viral-gaming-shorts.yml` | 15:00 |
| gaming-longform | `gaming-longform.yml` | 17:00 every 2 days |
| upload-approved | `upload-approved-youtube.yml` | every 2h from 00:00 |
| brain-6h / team-ops-6h | `autonomous-brain-cron.yml`, `team-ops-research.yml` | every 6h from 02:00 |
| trend-queue-6h | `trend-queue-daily.yml` | every 6h from 02:15 |
| shared-browser-8h | `shared-browser.yml` | every 8h from 02:00 |
| daily-rd | `daily-rd-upgrade.yml` | 06:00 |
| revenue-hunter | `revenue-hunter-daily.yml` | 02:00 |
| ai-manager-debate | `ai-manager-debate.yml` | 09:00 |
| yt-analytics | `yt-analytics-sync.yml` | 08:30 |

## Safety behaviour

- **No double publish.** Each job writes `fired:<key>:<beirut-date>` to KV with a
  48h TTL, so a repeated tick in the same minute is ignored.
- **No duplicate run.** Before dispatching, the Worker asks GitHub whether that
  workflow already has a `queued` or `in_progress` run and skips if so.
- **Manual trigger is gated.** Without the `x-ops-token` header the Worker
  answers 401 and dispatches nothing.

## Rollback

Delete the `[triggers]` block in `wrangler.toml`, redeploy, and revert the
patch commit. GitHub schedules come back exactly as they were.
