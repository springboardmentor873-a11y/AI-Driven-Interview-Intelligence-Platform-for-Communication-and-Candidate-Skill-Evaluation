import asyncio
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-proxy-server"])
        pg = await (await b.new_context(viewport={"width": 1440, "height": 900})).new_page()
        await pg.goto("http://127.0.0.1:8000/login"); await pg.wait_for_load_state("networkidle")
        # keyboard-only sign in
        await pg.keyboard.press("Tab"); await pg.focus("input[type=email]")
        await pg.keyboard.type("recruiter@smarthire.ai"); await pg.keyboard.press("Tab"); await pg.keyboard.type("Recruiter@123"); await pg.keyboard.press("Enter")
        await pg.wait_for_timeout(1500); print("signed in:", "/recruiter" in pg.url)
        await pg.keyboard.press("ArrowDown"); await pg.keyboard.press("ArrowDown"); await pg.keyboard.press("Enter"); await pg.wait_for_timeout(1000)
        print("opened candidate via keys:", pg.url)
        await pg.goto("http://127.0.0.1:8000/interviews/1/report"); await pg.wait_for_load_state("networkidle")
        btn = pg.locator("#question-detail li > button").first
        await btn.focus(); await pg.keyboard.press("Enter"); await pg.wait_for_timeout(300)
        print("enter expands line:", await btn.get_attribute("aria-expanded"))
        await pg.keyboard.press("ArrowDown"); await pg.wait_for_timeout(300)
        print("arrow moves to next line:", await pg.locator("#question-detail li[data-active] > button").first.inner_text())
        await pg.keyboard.press("f"); await pg.wait_for_timeout(200)
        print("focus mode shown:", await pg.locator("span.text-clay-ink", has_text="focus").count())
        await pg.keyboard.press("Control+k"); await pg.wait_for_timeout(300)
        print("palette opens:", await pg.locator("[role=dialog]").count())
        await b.close()
asyncio.run(main())
