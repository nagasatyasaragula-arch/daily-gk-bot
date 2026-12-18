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



def render_news_poster(data: dict, photo_bytes: bytes | None, path: Path):
    'Render the fixed Daily GK 12 PM editorial-news master template.'
    import base64
    from html import escape

    category = str(data.get("category", "Polity/Law")).strip().lower()
    themes = {
        "economy": ("#102b46", "#e7a52d", "#f5f0e4", "#c98b23"),
        "economy/trade": ("#102b46", "#e7a52d", "#f5f0e4", "#c98b23"),
        "banking": ("#073f45", "#d6ad36", "#f2f5ed", "#b78b1f"),
        "banking/rbi": ("#073f45", "#d6ad36", "#f2f5ed", "#b78b1f"),
        "polity/law": ("#243b59", "#d8a83e", "#f7f2e8", "#a63843"),
        "polity": ("#243b59", "#d8a83e", "#f7f2e8", "#a63843"),
        "law": ("#243b59", "#d8a83e", "#f7f2e8", "#a63843"),
        "international relations": ("#172b40", "#c5a35a", "#f2f0e7", "#78815c"),
        "ir/wars": ("#172b40", "#c5a35a", "#f2f0e7", "#78815c"),
        "science & technology": ("#101f42", "#f0a52b", "#edf4f5", "#29a9c4"),
        "science": ("#101f42", "#f0a52b", "#edf4f5", "#29a9c4"),
        "environment": ("#183f32", "#e0b34e", "#f1f0df", "#9b7b35"),
        "art/culture/history": ("#59432e", "#d1a45b", "#f3ecdf", "#9a7043"),
        "history": ("#59432e", "#d1a45b", "#f3ecdf", "#9a7043"),
    }
    bg, gold, paper, accent = next((v for k,v in themes.items() if k in category), themes["polity/law"])
    title = escape(str(data.get("title", "Current Affairs")))
    subject = escape(str(data.get("subject", "UPSC • SSC • APPSC")))
    summary = escape(str(data.get("summary", "")))
    points = data.get("key_points") or [str(data.get("body", ""))]
    points_html = "".join(f'<li>{escape(str(x))}</li>' for x in points if str(x).strip())
    steps = data.get("visual_steps") or ["ISSUE", "KEY PROVISION", "EXAM RELEVANCE"]
    steps = [str(x) for x in steps[:3]]
    while len(steps) < 3: steps.append("KEY FACT")
    steps_html = "".join(f'<div class="step"><span>{i+1:02d}</span><b>{escape(x)}</b></div>' for i,x in enumerate(steps))
    capsule_label = escape(str(data.get("capsule_label", "EXAM FOCUS")))
    capsule_value = escape(str(data.get("capsule_value", "Important facts for competitive exams")))
    photo = ""
    if photo_bytes:
        photo = "data:image/jpeg;base64," + base64.b64encode(photo_bytes).decode("ascii")
    photo_html = f'<img class="photo" src="{photo}" />' if photo else '<div class="photo-fallback">DAILY CURRENT AFFAIRS<br><span>NEWS BRIEFING</span></div>'
    page = f'''<!doctype html><html><head><meta charset="utf-8"><style>
    *{{box-sizing:border-box}} @page{{size:1080px 1350px;margin:0}}
    body{{margin:0;width:1080px;height:1350px;background:{bg};color:#fff;font-family:Arial,Helvetica,sans-serif}}
    .outer{{height:100%;padding:46px 58px 34px;display:flex;flex-direction:column;gap:18px;position:relative;overflow:hidden}}
    .top{{display:flex;justify-content:center;align-items:center}}
    .pill{{border:2px solid {gold};border-radius:30px;padding:10px 28px;color:{gold};font-size:22px;font-weight:800;letter-spacing:2px}}
    .hero{{display:grid;grid-template-columns:1fr 330px;gap:28px;align-items:center;min-height:275px}}
    .eyebrow{{font-size:22px;letter-spacing:4px;color:{gold};font-weight:800;margin-bottom:18px}}
    h1{{font-size:58px;line-height:1.04;margin:0;color:#fff;font-weight:900;letter-spacing:-1px}}
    .photo{{width:330px;height:245px;object-fit:cover;border-radius:20px;border:3px solid {gold}}}
    .photo-fallback{{width:330px;height:245px;border:2px solid {gold};border-radius:20px;display:flex;flex-direction:column;align-items:center;justify-content:center;color:{gold};font-size:22px;font-weight:900;letter-spacing:2px;text-align:center}}
    .photo-fallback span{{font-size:16px;margin-top:10px;color:#fff}}
    .summary{{font-size:27px;line-height:1.25;color:{paper};font-weight:600;border-left:6px solid {gold};padding:2px 0 2px 20px}}
    .visual{{display:flex;align-items:center;justify-content:center;gap:16px;padding:10px 0 4px}}
    .step{{flex:1;min-height:92px;display:flex;align-items:center;gap:12px;border-bottom:3px solid {gold};padding:10px 8px}}
    .step span{{font-size:20px;color:{gold};font-weight:900}}
    .step b{{font-size:21px;line-height:1.12;color:#fff;text-transform:uppercase}}
    .arrow{{font-size:28px;color:{gold};font-weight:bold}}
    .keycard{{background:rgba(255,255,255,.94);color:#182333;border-radius:22px;padding:22px 30px 20px;flex:1;min-height:0;overflow:hidden}}
    .keyhead{{font-size:22px;font-weight:900;letter-spacing:2px;color:{accent};margin-bottom:12px}}
    ul{{margin:0;padding-left:25px;display:flex;flex-direction:column;gap:9px}}
    li{{font-size:25px;line-height:1.19;padding-left:3px}}
    .capsule{{align-self:center;max-width:100%;border:2px solid {gold};border-radius:24px;padding:11px 24px;text-align:center;color:#fff;font-size:20px;line-height:1.2}}
    .capsule b{{color:{gold};letter-spacing:1px}}
    footer{{font-size:20px;letter-spacing:1px;color:#e5dfd1;text-align:center;border-top:1px solid rgba(255,255,255,.3);padding-top:14px}}
    </style></head><body><main class="outer">
      <div class="top"><div class="pill">{subject}</div></div>
      <section class="hero"><div><div class="eyebrow">DAILY CURRENT AFFAIRS</div><h1>{title}</h1></div>{photo_html}</section>
      <div class="summary">{summary}</div>
      <section class="visual">{steps_html}</section>
      <section class="keycard"><div class="keyhead">KEY POINTS</div><ul>{points_html}</ul></section>
      <div class="capsule"><b>{capsule_label}</b> &nbsp; {capsule_value}</div>
      <footer>Daily Gk @ dailygkon</footer>
    </main></body></html>'''
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page_obj = browser.new_page(viewport={"width":1080,"height":1350}, device_scale_factor=1)
        page_obj.set_content(page, wait_until="load")
        page_obj.screenshot(path=str(path), full_page=True)
        browser.close()
