"""Visual regression check for the main screens.

    python scripts/qa/visual_regression.py baseline   # record reference screenshots
    python scripts/qa/visual_regression.py            # compare against them, exit 1 on change

Needs a running app (BASE_URL, default http://127.0.0.1:8000) with the demo seed, Playwright and Pillow.
Animations are frozen and the clock is not shown, so differences mean the layout or styling changed.
"""
import asyncio
import os
import sys
from pathlib import Path

from PIL import Image, ImageChops
from playwright.async_api import async_playwright

BASE = os.environ.get("BASE_URL", "http://127.0.0.1:8000")
ROOT = Path(__file__).parent / "baseline"
OUT = Path(__file__).parent / "current"
THRESHOLD = float(os.environ.get("VR_THRESHOLD", "0.006"))  # share of pixels allowed to differ
ACCOUNTS = {"candidate": ("candidate@smarthire.ai", "Candidate@123"), "recruiter": ("recruiter@smarthire.ai", "Recruiter@123"),
            "admin": ("admin@smarthire.ai", "Admin@123")}
PAGES = {"anon": ["/login"], "candidate": ["/dashboard", "/interviews/new", "/account"],
         "recruiter": ["/recruiter", "/interviews/1/report"], "admin": ["/admin", "/admin/users", "/admin/settings"]}
FREEZE = "*,*::before,*::after{animation:none!important;transition:none!important;caret-color:transparent!important}"


async def capture(folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    shots = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--no-proxy-server"])
        for who, paths in PAGES.items():
            ctx = await browser.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
            pg = await ctx.new_page()
            if who != "anon":
                await pg.goto(BASE + "/login")
                email, pw = ACCOUNTS[who]
                await pg.fill("#email", email)
                await pg.fill("#pw", pw)
                await pg.get_by_role("button", name="Sign in").click()
                await pg.wait_for_timeout(1200)
            for path in paths:
                await pg.goto(BASE + path)
                await pg.wait_for_load_state("networkidle")
                await pg.add_style_tag(content=FREEZE)
                await pg.wait_for_timeout(600)
                f = folder / f"{who}{path.replace('/', '_')}.png"
                await pg.screenshot(path=str(f), full_page=False)
                shots.append(f)
            await ctx.close()
        await browser.close()
    return shots


def diff_ratio(a: Path, b: Path) -> float:
    ia, ib = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
    if ia.size != ib.size:
        return 1.0
    d = ImageChops.difference(ia, ib).convert("L").point(lambda v: 255 if v > 24 else 0)
    return sum(d.histogram()[255:]) / (ia.size[0] * ia.size[1])


def main() -> int:
    if sys.argv[1:] == ["baseline"]:
        shots = asyncio.run(capture(ROOT))
        print(f"Recorded {len(shots)} baseline screenshots in {ROOT}")
        return 0
    shots = asyncio.run(capture(OUT))
    failed = 0
    for f in shots:
        ref = ROOT / f.name
        if not ref.exists():
            print(f"NEW   {f.name} (no baseline)")
            continue
        r = diff_ratio(ref, f)
        ok = r <= THRESHOLD
        failed += not ok
        print(f"{'OK  ' if ok else 'DIFF'}  {f.name}  {r * 100:.2f}% pixels changed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
