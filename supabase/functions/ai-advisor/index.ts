const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });
  if (req.method !== "POST") {
    return new Response(JSON.stringify({ error: "Method not allowed" }), {
      status: 405,
      headers: { ...CORS, "Content-Type": "application/json" },
    });
  }
  try {
    const body = await req.json().catch(() => ({}));
    const items = Array.isArray(body.items) ? body.items : [];
    const waste = Array.isArray(body.waste) ? body.waste : [];
    const recipes = Array.isArray(body.recipes) ? body.recipes : [];

    const low = items.filter((i: any) => Number(i.stock ?? i.qty ?? 0) <= Number(i.par ?? i.min ?? 1));
    const lowNames = low.slice(0, 6).map((i: any) => i.name || "Item").join(", ");
    const wasteCount = waste.length;
    const summary = `Bar snapshot: ${items.length} tracked items (${low.length} at/below par${lowNames ? `: ${lowNames}` : ""}), ${wasteCount} waste logs, ${recipes.length} recipes.`;

    let reply = "";
    const groqKey = Deno.env.get("GROQ_API_KEY");
    if (groqKey) {
      const r = await fetch("https://api.groq.com/openai/v1/chat/completions", {
        method: "POST",
        headers: { "Content-Type": "application/json", "Authorization": `Bearer ${groqKey}` },
        body: JSON.stringify({
          model: "openai/gpt-oss-120b",
          temperature: 0.4,
          max_tokens: 260,
          messages: [
            { role: "system", content: "You are a concise bar operations advisor for BarMX JIGGER. Give 3 actionable bullet tips based on the shift data." },
            { role: "user", content: `${summary}\nLow stock JSON: ${JSON.stringify(low.slice(0, 10))}\nRecent waste: ${JSON.stringify(waste.slice(0, 10))}` },
          ],
        }),
      }).catch(() => null);
      if (r && r.ok) {
        const j = await r.json().catch(() => ({}));
        reply = j?.choices?.[0]?.message?.content?.trim() || "";
      }
    }

    if (!reply) {
      const tips = [];
      if (low.length > 0) tips.push(`• Reorder priority: ${lowNames} (${low.length} item(s) at or below par).`);
      else tips.push("• Stock levels look healthy — keep par levels updated before weekend rush.");
      if (wasteCount > 0) tips.push(`• Audit the ${wasteCount} logged waste entries and tighten free-pour checks with a -30ml/-45ml jigger.`);
      else tips.push("• Zero waste logged this shift — remind staff to log spills or comps immediately.");
      if (recipes.length > 0) tips.push(`• Review pour cost % on your top ${Math.min(3, recipes.length)} sellers and target 18–22% for spirits.`);
      else tips.push("• Add your top 5 cocktails in Recipes to unlock live Pour Cost % tracking.");
      reply = `${summary}\n\n${tips.join("\n")}`;
    }

    return new Response(JSON.stringify({ reply }), {
      status: 200,
      headers: { ...CORS, "Content-Type": "application/json" },
    });
  } catch (e) {
    return new Response(JSON.stringify({ reply: "Could not analyze shift data right now. Please try again." }), {
      status: 200,
      headers: { ...CORS, "Content-Type": "application/json" },
    });
  }
});
