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
    """Render the approved Daily GK 1080x1350 news poster layout."""
    import base64
    from html import escape

    category = str(data.get("category", "Polity/Law")).strip().lower()
    themes = {
        "economy": ("#082b4c", "#ffd12f", "#b50d18", "#0e4d7c"),
        "economy/trade": ("#082b4c", "#ffd12f", "#b50d18", "#0e4d7c"),
        "banking": ("#073e45", "#f4c542", "#a70f1b", "#126b70"),
        "banking/rbi": ("#073e45", "#f4c542", "#a70f1b", "#126b70"),
        "polity/law": ("#092d55", "#ffd12f", "#b20e19", "#155b91"),
        "polity": ("#092d55", "#ffd12f", "#b20e19", "#155b91"),
        "law": ("#092d55", "#ffd12f", "#b20e19", "#155b91"),
        "international relations": ("#102c49", "#e9c36a", "#a70f1b", "#315e78"),
        "science & technology": ("#061e48", "#ffca28", "#b20e19", "#087eaa"),
        "science": ("#061e48", "#ffca28", "#b20e19", "#087eaa"),
        "environment": ("#123d32", "#e9c84b", "#a70f1b", "#39805a"),
        "art/culture/history": ("#503820", "#e8c06a", "#a70f1b", "#956b39"),
        "history": ("#503820", "#e8c06a", "#a70f1b", "#956b39"),
    }
    bg, gold, red, accent = next((v for k, v in themes.items() if k in category), themes["polity/law"])
    esc = lambda x: escape(str(x or ""))
    title = esc(data.get("title", "Current Affairs"))
    subject = esc(data.get("subject", "UPSC / SSC / APPSC"))
    summary = esc(data.get("summary", "WHO: Not specified  |  WHAT: See key points  |  WHEN: Not specified  |  WHERE: Not specified"))
    points = [str(x).strip() for x in (data.get("key_points") or []) if str(x).strip()]
    if not points:
        points = [str(data.get("body", "Read the source for key details."))]
    points = points[:5]
    points_html = "".join(f'<li><span class="bullet">◆</span><span>{esc(x)}</span></li>' for x in points)
    steps = [str(x).strip() for x in (data.get("visual_steps") or []) if str(x).strip()][:3]
    while len(steps) < 3:
        steps.append(["BACKGROUND", "KEY ACTION", "OUTCOME / IMPACT"][len(steps)])
    step_html = "".join(f'<div class="step"><span class="stepno">0{i+1}</span><b>{esc(x)}</b></div>' for i, x in enumerate(steps))
    capsule_label = esc(data.get("capsule_label", "EXAM FOCUS"))
    capsule_value = esc(data.get("capsule_value", "Key facts from the source"))
    if photo_bytes:
        photo_uri = "data:image/jpeg;base64," + base64.b64encode(photo_bytes).decode("ascii")
        hero_visual = f'<img class="hero-photo" src="{photo_uri}" />'
    else:
        hero_visual = '<div class="hero-fallback"><div class="orbit">✦</div><strong>DAILY CURRENT AFFAIRS</strong><span>TOPIC VISUAL</span></div>'

    page = f'''<!doctype html><html><head><meta charset="utf-8"><style>
    *{{box-sizing:border-box}} @page{{size:1080px 1350px;margin:0}}
    html,body{{margin:0;width:1080px;height:1350px;overflow:hidden}}
    body{{font-family:Arial,Helvetica,sans-serif;background:{bg};color:#fff}}
    .poster{{height:1350px;width:1080px;padding:22px 34px 18px;display:flex;flex-direction:column;gap:13px;overflow:hidden;position:relative;background:radial-gradient(ellipse at 50% 30%,{accent} 0%,{bg} 72%)}}
    .header{{height:54px;display:flex;justify-content:center;align-items:center;position:relative;flex:none}}
    .header:before,.header:after{{content:"";height:4px;width:135px;background:{gold};position:absolute;top:25px}}
    .header:before{{left:105px}} .header:after{{right:105px}}
    .pill{{z-index:1;background:#07315c;border:2px solid {gold};border-radius:30px;padding:9px 30px;font-size:25px;font-weight:900;letter-spacing:1px;box-shadow:0 5px 12px #00172b88}}
    .hero{{height:380px;position:relative;flex:none;border-radius:22px;overflow:hidden;border:2px solid #ffffff30;background:#082746}}
    .hero-photo{{width:100%;height:100%;object-fit:cover;display:block;filter:saturate(1.08)}}
    .hero:after{{content:"";position:absolute;inset:0;background:linear-gradient(90deg,#00172bdc 0%,#00172b99 50%,#00172b22 100%),linear-gradient(0deg,#00172b88,transparent 60%)}}
    .hero-fallback{{height:100%;display:flex;flex-direction:column;justify-content:center;align-items:center;color:{gold};gap:12px;background:linear-gradient(135deg,{accent},{bg})}}
    .hero-fallback .orbit{{font-size:90px}} .hero-fallback strong{{font-size:28px}} .hero-fallback span{{font-size:18px;letter-spacing:4px;color:white}}
    .headline{{position:absolute;z-index:2;left:28px;right:28px;bottom:23px;text-shadow:0 4px 8px #000;}}
    .eyebrow{{font-size:19px;letter-spacing:4px;font-weight:900;color:{gold};margin-bottom:8px}}
    h1{{font-size:61px;line-height:1.0;margin:0;font-weight:950;letter-spacing:-1.2px;max-height:150px;overflow:hidden}}
    .summary{{min-height:82px;max-height:94px;flex:none;border-radius:48px;background:linear-gradient(180deg,#ffe66b,#ffc928);color:#101c2a;border:2px solid #fff1a6;box-shadow:0 5px 12px #00172b66;padding:12px 22px;display:flex;align-items:center;justify-content:center;text-align:center;font-size:23px;line-height:1.18;font-weight:800;overflow:hidden}}
    .diagram{{height:118px;flex:none;display:flex;align-items:stretch;gap:12px;padding:3px 4px}}
    .step{{flex:1;min-width:0;border:1px solid #ffffff45;border-bottom:5px solid {gold};border-radius:13px;background:#ffffff12;padding:12px 14px;display:flex;flex-direction:column;justify-content:center;gap:7px;box-shadow:inset 0 0 18px #ffffff0b}}
    .stepno{{font-size:17px;font-weight:900;color:{gold};letter-spacing:2px}}
    .step b{{font-size:22px;line-height:1.12;text-transform:uppercase;color:#fff}}
    .keycard{{flex:1;min-height:0;background:rgba(255,255,255,.96);color:#142235;border-radius:25px;padding:17px 25px 14px;box-shadow:0 7px 18px #00172b66;overflow:hidden}}
    .keyhead{{font-size:26px;line-height:1;font-weight:950;letter-spacing:2px;color:{accent};text-align:center;margin:0 0 12px}}
    ul{{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:9px}}
    li{{display:flex;gap:12px;align-items:flex-start;font-size:23px;line-height:1.16;font-weight:600}}
    .bullet{{color:{accent};font-size:16px;padding-top:4px;flex:none}}
    .capsule{{height:78px;flex:none;border:3px solid {gold};border-radius:24px;background:#031d3c;color:#fff;padding:10px 22px;display:flex;align-items:center;justify-content:center;text-align:center;font-size:22px;line-height:1.15;box-shadow:0 4px 10px #00172b66}}
    .capsule b{{color:{gold};margin-right:10px;letter-spacing:1px}}
    footer{{height:75px;flex:none;border:3px solid {gold};border-radius:42px;background:linear-gradient(90deg,#a9000b,#d31319,#a9000b);display:flex;align-items:center;justify-content:center;font-size:43px;line-height:1;font-weight:950;letter-spacing:.2px;color:#fff;text-shadow:0 2px 4px #650000}}
    footer span{{color:#ffe21c;margin-left:10px}}
    </style></head><body><main class="poster">
      <div class="header"><div class="pill">{subject}</div></div>
      <section class="hero">{hero_visual}<div class="headline"><div class="eyebrow">DAILY CURRENT AFFAIRS</div><h1>{title}</h1></div></section>
      <div class="summary">{summary}</div>
      <section class="diagram">{step_html}</section>
      <section class="keycard"><div class="keyhead">KEY POINTS</div><ul>{points_html}</ul></section>
      <div class="capsule"><b>{capsule_label}</b>{capsule_value}</div>
      <footer>Daily Gk @ <span>dailygkon</span></footer>
    </main></body></html>'''
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page_obj = browser.new_page(viewport={"width":1080,"height":1350}, device_scale_factor=1)
        page_obj.set_content(page, wait_until="load")
        page_obj.screenshot(path=str(path), full_page=True)
        browser.close()
