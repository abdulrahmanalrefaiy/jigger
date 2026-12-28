// Kai & BarMX Exact-Schedule Cron Worker ($0 Cloudflare Free Tier)
// Triggers GitHub Actions workflows on exact UTC times (Beirut = UTC+2 winter / UTC+3 summer)
// Secrets needed in Cloudflare Worker: GITHUB_TOKEN, GITHUB_REPO (optional)

const REPO = "abdulrahmanalrefaiy/jigger";

const SCHEDULE = {
  "0 6 * * *": ["kai-autopilot.yml"],                  // 08:00 Beirut: morning autopilot brief
  "0 9 * * *": ["athar-shorts.yml"],                   // 11:00 Beirut: Athar Short #1
  "0 13 * * *": ["barmx-jigger-reels.yml"],            // 15:00 Beirut: BarMX / JIGGER Short
  "0 17 * * *": ["athar-shorts.yml"],                  // 19:00 Beirut: Athar Short #2
  "0 19 * * *": ["kai-autopilot.yml"],                 // 21:00 Beirut: evening check
};

async function dispatch(env, wf) {
  const repo = env.GITHUB_REPO || REPO;
  const r = await fetch(`https://api.github.com/repos/${repo}/actions/workflows/${wf}/dispatches`, {
    method: "POST",
    headers: {
      "Authorization": `Bearer ${env.GITHUB_TOKEN}`,
      "Accept": "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "BarMX-Cloudflare-Cron/1.0",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ ref: "main" }),
  });
  return `${wf}:${r.status}`;
}

export default {
  async scheduled(event, env, ctx) {
    const workflows = SCHEDULE[event.cron] || [];
    ctx.waitUntil(Promise.all(workflows.map((wf) => dispatch(env, wf))));
  },
  async fetch() {
    return new Response("BarMX Kai Cron Worker OK", { status: 200 });
  },
};
