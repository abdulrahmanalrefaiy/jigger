/**
 * Kai 9000 — Ops Cron
 *
 * Replaces GitHub Actions `schedule:` for every BarMX/JIGGER workflow with a
 * Cloudflare Worker cron that fires at exact Asia/Beirut wall-clock times.
 *
 * Why: GitHub's scheduler drifts (the 16:00 UTC JIGGER Reels slot actually ran
 * at 20:15 UTC on 2026-12-27 — 4h15m late). Cloudflare cron triggers are
 * minute-accurate, so publishing lands when it is supposed to.
 *
 * Design notes
 * - One cron entry ("*\/5 * * * *") drives everything. Each tick resolves the
 *   current Asia/Beirut date/time via Intl, so winter (UTC+2) and summer
 *   (UTC+3) both work with no config change.
 * - Every schedule is keyed, and a KV marker per key per Beirut date prevents
 *   a double fire if two ticks land inside the same minute.
 * - Before dispatching, the Worker checks the workflow's recent runs and skips
 *   if something is already queued or in_progress, so a slow run never gets a
 *   duplicate. This is the server-side equivalent of detectSafeWorkflowIntent.
 * - Read-only until dispatch: the Worker never edits repo files.
 */

const SCHEDULES = [
  // --- publishing pipelines (exact Beirut times) ---
  { key: "jigger-reels-morning", workflow: "barmx-jigger-reels.yml", at: "06:00" },
  { key: "jigger-reels-evening", workflow: "barmx-jigger-reels.yml", at: "18:00" },
  { key: "athar-shorts-morning", workflow: "athar-shorts.yml", at: "11:00" },
  { key: "athar-shorts-afternoon", workflow: "athar-shorts.yml", at: "17:00" },
  { key: "athar-shorts-night", workflow: "athar-shorts.yml", at: "23:00" },
  { key: "athar-story", workflow: "athar-daily-story.yml", at: "20:00" },
  { key: "latte-art-morning", workflow: "latte-art-shorts.yml", at: "12:00" },
  { key: "latte-art-evening", workflow: "latte-art-shorts.yml", at: "21:00" },
  { key: "viral-gaming", workflow: "viral-gaming-shorts.yml", at: "15:00" },
  {
    key: "gaming-longform",
    workflow: "gaming-longform.yml",
    at: "17:00",
    everyNDays: 2,
    anchor: "2026-12-27", // matches the 0 15 */2 * * parity in UTC
  },
  { key: "upload-approved", workflow: "upload-approved-youtube.yml", at: "00:00", everyHours: 2 },

  // --- operations ---
  { key: "brain-6h", workflow: "autonomous-brain-cron.yml", at: "02:00", everyHours: 6 },
  { key: "team-ops-6h", workflow: "team-ops-research.yml", at: "02:00", everyHours: 6 },
  { key: "trend-queue-6h", workflow: "trend-queue-daily.yml", at: "02:15", everyHours: 6 },
  { key: "shared-browser-8h", workflow: "shared-browser.yml", at: "02:00", everyHours: 8 },
  { key: "daily-rd", workflow: "daily-rd-upgrade.yml", at: "06:00" },
  { key: "revenue-hunter", workflow: "revenue-hunter-daily.yml", at: "02:00" },
  { key: "ai-manager-debate", workflow: "ai-manager-debate.yml", at: "09:00" },
  { key: "yt-analytics", workflow: "yt-analytics-sync.yml", at: "08:30" },
];

const BEIRUT = "Asia/Beirut";

function beirutNow(now = new Date()) {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: BEIRUT,
    hour12: false,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).formatToParts(now);

  const get = (type) => parts.find((p) => p.type === type)?.value ?? "00";
  const date = `${get("year")}-${get("month")}-${get("day")}`;
  return {
    date,
    time: `${get("hour")}:${get("minute")}`,
    hour: Number(get("hour")),
    minute: Number(get("minute")),
  };
}

function daysBetween(fromISO, toISO) {
  const a = Date.parse(`${fromISO}T00:00:00Z`);
  const b = Date.parse(`${toISO}T00:00:00Z`);
  return Math.round((b - a) / 86400000);
}

/** True when this schedule is due on the current Beirut minute. */
function isDue(schedule, clock) {
  const [hh, mm] = schedule.at.split(":").map(Number);

  if (schedule.everyHours) {
    const due = clock.hour % schedule.everyHours === 0 && clock.minute === mm;
    return due;
  }
  if (schedule.everyNDays) {
    const gap = daysBetween(schedule.anchor, clock.date);
    return gap >= 0 && gap % schedule.everyNDays === 0 && clock.time === schedule.at;
  }
  return clock.time === schedule.at && hh === clock.hour && mm === clock.minute;
}

async function gh(env, path, init = {}) {
  const res = await fetch(`https://api.github.com/repos/${env.GITHUB_OWNER}/${env.GITHUB_REPO}${path}`, {
    ...init,
    headers: {
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      Authorization: `Bearer ${env.GITHUB_TOKEN}`,
      "User-Agent": "Kai-Ops-Cron/1.0",
      ...(init.headers || {}),
    },
  });
  const text = await res.text();
  let body = {};
  try {
    body = text ? JSON.parse(text) : {};
  } catch {
    body = { raw: text.slice(0, 300) };
  }
  return { ok: res.ok, status: res.status, body };
}

/** Skip if a run for this workflow is already queued or running. */
async function hasLiveRun(env, workflow) {
  const { ok, body } = await gh(env, `/actions/workflows/${workflow}/runs?per_page=5`);
  if (!ok) return false;
  const runs = body.workflow_runs || [];
  return runs.some((r) => r.status === "in_progress" || r.status === "queued");
}

async function dispatch(env, schedule) {
  const res = await gh(env, `/actions/workflows/${schedule.workflow}/dispatches`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ref: env.DEFAULT_REF || "main" }),
  });
  return res;
}

async function runDue(env, clock, forceKey = null) {
  const results = [];
  for (const schedule of SCHEDULES) {
    if (!forceKey && !isDue(schedule, clock)) continue;
    if (forceKey && schedule.key !== forceKey) continue;

    const marker = `fired:${schedule.key}:${clock.date}`;
    if (env.OPS_KV) {
      const seen = await env.OPS_KV.get(marker);
      if (seen && !forceKey) {
        results.push({ key: schedule.key, skipped: "already-fired-today" });
        continue;
      }
    }

    if (await hasLiveRun(env, schedule.workflow)) {
      results.push({ key: schedule.key, skipped: "run-already-queued-or-running" });
      continue;
    }

    const res = await dispatch(env, schedule);
    if (res.ok) {
      if (env.OPS_KV) await env.OPS_KV.put(marker, new Date().toISOString(), { expirationTtl: 172800 });
      results.push({ key: schedule.key, workflow: schedule.workflow, dispatched: true });
    } else {
      results.push({ key: schedule.key, workflow: schedule.workflow, error: res.status, detail: res.body });
    }
  }
  return results;
}

export default {
  async scheduled(event, env, ctx) {
    const clock = beirutNow();
    ctx.waitUntil(
      runDue(env, clock).then((results) => {
        if (results.length) console.log("kai-ops-cron", clock.date, clock.time, JSON.stringify(results));
      }),
    );
  },

  // Manual trigger: GET /?key=jigger-reels-evening with header x-ops-token
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname !== "/") return new Response("Kai Ops Cron", { status: 200 });

    if (!env.OPS_TOKEN || request.headers.get("x-ops-token") !== env.OPS_TOKEN) {
      return Response.json({ error: "unauthorized" }, { status: 401 });
    }

    const key = url.searchParams.get("key");
    if (!key) {
      const clock = beirutNow();
      return Response.json({ beirut: clock, schedules: SCHEDULES });
    }
    const results = await runDue(env, beirutNow(), key);
    return Response.json({ key, results });
  },
};
