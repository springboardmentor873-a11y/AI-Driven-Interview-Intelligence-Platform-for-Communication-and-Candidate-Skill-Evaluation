# Design and accessibility QA

Run against a local server with the seeded demo (`docker compose up`, or the Windows launcher), from the repo root:

```
pip install playwright && playwright install chromium
python scripts/qa/screenshots.py dark     # every screen to /tmp/qa (needs a fake camera: run headed or with Chrome flags)
python scripts/qa/a11y_check.py           # axe-core WCAG 2.2 AA on 16 pages; prints VIOLATIONS n
python scripts/qa/visual_regression.py baseline   # record reference screenshots (needs Pillow)
python scripts/qa/visual_regression.py            # compare; exits 1 when a screen changed beyond 0.6% of pixels
python scripts/qa/keyboard_check.py       # sign-in, list, receipt, focus mode and palette by keyboard only
cd frontend && npm run lint:design        # slop check: gradients, radius, shadows, fonts, colours, record red
```
