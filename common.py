import json, os, time, html
from pathlib import Path
from google import genai
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
OUT.mkdir(exist_ok=True)
MODEL = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"


def generate_json(prompt: str):
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    last = None
    for attempt in range(6):
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config={"response_mime_type": "application/json"},
            )
            return json.loads(response.text)
        except Exception as exc:
            last = exc
            if attempt == 5:
                break
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"Gemini generation failed: {last}")


def render_poster(title: str, body: str, path: Path, accent="#245b8f"):
    safe_title, safe_body = html.escape(title), html.escape(body).replace("\n", "<br>")
    page = f'''<!doctype html><html><head><meta charset="utf-8"><style>
    *{{box-sizing:border-box}} body{{margin:0;width:1080px;height:1350px;background:#f7f3e9;color:#182333;font-family:Arial,sans-serif}}
    .frame{{height:100%;padding:76px;border:18px solid {accent};display:flex;flex-direction:column;justify-content:space-between}}
    .brand{{font-size:30px;letter-spacing:4px;color:{accent};font-weight:bold}} h1{{font-size:64px;line-height:1.08;margin:35px 0}} .body{{font-size:39px;line-height:1.42;white-space:normal}}
    footer{{font-size:26px;color:#526070;border-top:2px solid #c9c2b5;padding-top:24px}}
    </style></head><body><div class="frame"><div><div class="brand">DAILY CURRENT AFFAIRS</div><h1>{safe_title}</h1><div class="body">{safe_body}</div></div><footer>Daily Gk @ dailygkon</footer></div></body></html>'''
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page_obj = browser.new_page(viewport={"width":1080,"height":1350}, device_scale_factor=1)
        page_obj.set_content(page, wait_until="load")
        page_obj.screenshot(path=str(path), full_page=True)
        browser.close()
