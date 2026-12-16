import asyncio, json, sys
from playwright.async_api import async_playwright
BASE = "http://127.0.0.1:8000"
AXE = open("/home/claude/smarthire-ai/frontend/node_modules/axe-core/axe.min.js").read()
PAGES = {"candidate": ["/dashboard", "/history", "/interviews/new", "/account"], "recruiter": ["/recruiter", "/interviews/1/report", "/recruiter/calibration", "/recruiter/review", "/recruiter/question-bank"], "public": ["/login", "/register", "/verify"], "admin": ["/admin", "/admin/users", "/admin/settings", "/admin/activity"]}
async def run(pg, path, scheme, out):
    await pg.goto(BASE + path); await pg.wait_for_load_state("networkidle"); await pg.wait_for_timeout(700)
    await pg.add_script_tag(content=AXE)
    r = await pg.evaluate("axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21aa','wcag22aa']}}).then(r => r.violations.map(v => ({id: v.id, impact: v.impact, n: v.nodes.length, sample: v.nodes[0].target.join(' '), msg: v.nodes[0].failureSummary.slice(0,160)})))")
    out.append((scheme, path, r))
async def login(pg, e, p):
    await pg.goto(BASE + "/login"); await pg.wait_for_load_state("networkidle")
    await pg.fill("input[type=email]", e); await pg.fill("input[type=password]", p)
    await pg.get_by_role("button", name="Sign in", exact=True).click(); await pg.wait_for_timeout(1500)
async def main():
    out = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-proxy-server"])
        for scheme in ("light", "dark"):
            for who, paths in PAGES.items():
                ctx = await b.new_context(viewport={"width": 1440, "height": 900}, color_scheme=scheme, bypass_csp=True); pg = await ctx.new_page()
                if who == "candidate": await login(pg, "candidate@smarthire.ai", "Candidate@123")
                if who == "recruiter": await login(pg, "recruiter@smarthire.ai", "Recruiter@123")
                if who == "admin": await login(pg, "admin@smarthire.ai", "Admin@123")
                for path in paths: await run(pg, path, scheme, out)
                await ctx.close()
        await b.close()
    total = 0
    for scheme, path, r in out:
        for v in r:
            total += 1; print(f"{scheme:5} {path:28} {v['id']} [{v['impact']}] x{v['n']}  {v['sample'][:70]}  | {v['msg'][:120]}")
    print("VIOLATIONS", total, "pages", len(out))
asyncio.run(main())
