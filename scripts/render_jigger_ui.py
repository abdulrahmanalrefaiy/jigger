from pathlib import Path
CSS = """*{box-sizing:border-box;margin:0;padding:0}body{background:#0A0C0F;color:#F5F2EC;font-family:system-ui,-apple-system,Segoe UI,sans-serif;padding:42px;display:flex;flex-direction:column;gap:22px;height:100vh;overflow:hidden}
.top{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #ffffff1a;padding-bottom:16px}
.b{display:flex;align-items:center;gap:12px;font-weight:900;font-size:26px;letter-spacing:.5px}.g{color:#D4A359}.ok{color:#34D399}
.pill{background:#D4A35922;color:#D4A359;border:1px solid #D4A35966;padding:6px 14px;border-radius:99px;font-weight:700;font-size:15px}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:18px}.card{background:#12161D;border:1px solid #ffffff14;border-radius:20px;padding:24px}
.kpi b{font-size:44px;display:block;margin-top:8px}.kpi small{color:#98A2B3;font-size:16px}
table{width:100%;border-collapse:collapse;font-size:20px}th,td{padding:16px 14px;border-bottom:1px solid #ffffff10;text-align:left}th{color:#98A2B3;font-size:15px;text-transform:uppercase}
.row{display:flex;gap:10px;flex-wrap:wrap;margin-top:14px}.tg{background:#34D39922;color:#34D399;border:1px solid #34D39966;padding:8px 16px;border-radius:99px;font-weight:700;font-size:16px}
.tg.off{background:#0A0C0F;color:#98A2B3;border-color:#ffffff22}.msg{background:#0A0C0F;border-left:4px solid #D4A359;padding:14px 18px;border-radius:12px;margin-bottom:12px;font-size:20px}"""
SCREENS = [
("Inventory & Par Control", "Shift Count", """<div class="grid"><div class="card kpi"><small>Pour Cost %</small><b class="ok">18.4%</b></div><div class="card kpi"><small>Items Below Par</small><b class="g">4</b></div><div class="card kpi"><small>Order Draft</small><b>Ready</b></div></div>
<div class="card"><table><tr><th>Item</th><th>On Hand</th><th>Par</th><th>Order</th><th>Status</th></tr>
<tr><td>London Dry Gin (700ml)</td><td>1.4 btl</td><td>4 btl</td><td class="g">+3</td><td class="ok">Order</td></tr>
<tr><td>Reposado Tequila (700ml)</td><td>0.6 btl</td><td>3 btl</td><td class="g">+3</td><td class="g">Low</td></tr>
<tr><td>Fresh Lime Juice (L)</td><td>1.0 L</td><td>3 L</td><td class="g">+2</td><td class="ok">Order</td></tr>
<tr><td>Campari (700ml)</td><td>2.8 btl</td><td>3 btl</td><td>—</td><td class="ok">Healthy</td></tr></table></div>"""),
("Team Hub — Roles & Chat", "8-Role RBAC", """<div class="grid" style="grid-template-columns:1fr 1fr"><div class="card"><b style="font-size:24px">Bar Lead · #bar-team</b><p style="color:#98A2B3;margin-top:6px">barmx.com/join?token=inv_9k2f...</p><div class="row"><span class="tg">✓ inventory</span><span class="tg">✓ recipes</span><span class="tg">✓ orders</span><span class="tg off">analytics</span><span class="tg">✓ chat</span></div></div>
<div class="card"><div class="msg"><small class="g">Bar Lead</small><div>Shift count done — 3 bottles gin added to order.</div></div><div class="msg"><small class="ok">GM</small><div>Approved! Sent WhatsApp draft to supplier.</div></div></div></div>"""),
("Recipe Cost & Margin Engine", "Exact Math", """<div class="grid"><div class="card kpi"><small>Negroni Cost</small><b>$2.14</b></div><div class="card kpi"><small>Menu Price</small><b class="g">$12.00</b></div><div class="card kpi"><small>Gross Margin</small><b class="ok">82.2%</b></div></div>
<div class="card"><table><tr><th>Ingredient</th><th>Pour</th><th>Unit Cost</th><th>Line Cost</th></tr><tr><td>London Dry Gin</td><td>30 ml</td><td>$0.032 / ml</td><td>$0.96</td></tr><tr><td>Sweet Vermouth</td><td>30 ml</td><td>$0.019 / ml</td><td>$0.57</td></tr><tr><td>Campari</td><td>30 ml</td><td>$0.020 / ml</td><td>$0.61</td></tr></table></div>"""),
("BarMX Partner Program", "15% Recurring", """<div class="grid"><div class="card kpi"><small>Monthly Plan</small><b>$29 / mo</b></div><div class="card kpi"><small>Annual Plan</small><b class="g">$290 / yr</b></div><div class="card kpi"><small>Your 15% Cut</small><b class="ok">$43.50 / yr</b></div></div>
<div class="card" style="font-size:24px;line-height:1.6">Refer <b>20 venues</b> on annual plans → <span class="ok"><b>$870/year</b></span> recurring.<br><span style="color:#98A2B3">Unique link: barmx.com/partner · No credit card needed to join.</span></div>""")
]
async def render_ui_shots(work_dir: Path, w=1920, h=1080):
    from playwright.async_api import async_playwright
    out = []
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": w, "height": h})
        for i, (title, pill, body) in enumerate(SCREENS):
            html = f"<html><head><style>{CSS}</style></head><body><div class='top'><div class='b'><span class='g'>◆</span> JIGGER <span style='color:#98A2B3;font-weight:500'>by BarMX</span></div><span class='pill'>{pill}</span></div><h1 style='font-size:40px'>{title}</h1>{body}</body></html>"
            await pg.set_content(html, wait_until="load")
            f = Path(work_dir) / f"shot_{i}.png"
            await pg.screenshot(path=str(f))
            out.append(f)
        await b.close()
    return out
