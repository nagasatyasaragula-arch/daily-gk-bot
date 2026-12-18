import os, re, json, html, datetime
import feedparser
from google import genai
from playwright.sync_api import sync_playwright

FEEDS = [
    "https://www.thehindu.com/news/national/feeder/default.rss",
    "https://www.thehindu.com/news/international/feeder/default.rss",
    "https://www.thehindu.com/business/Economy/feeder/default.rss",
    "https://www.thehindu.com/sci-tech/feeder/default.rss",
    "https://www.thehindu.com/news/national/andhra-pradesh/feeder/default.rss",
]
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
TODAY = datetime.datetime.now(IST).strftime("%d %B %Y")
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
OUT = "output"
L = ["A", "B", "C", "D"]

PROMPT = """You are a current affairs editor for UPSC, SSC and APPSC aspirants.
From the news items below, pick the 8 most exam-relevant ones.
Rules:
- Write in simple, clear English.
- Use your own words. Do not copy sentences from the source.
- Each update is max 2 short lines.
- Then write 5 MCQs based on these updates (4 options each).
- Explanation: 1 short line in English.
Return ONLY JSON in this format:
{"updates":[{"point":"...","exam":"UPSC/SSC/APPSC"}],
 "quiz":[{"q":"...","options":["...","...","...","..."],"answer":0,"explanation":"..."}]}
"answer" is the index (0-3) of the correct option.

NEWS:
{news}
"""

CSS = """
*{box-sizing:border-box;margin:0}
body{width:1080px;height:1350px;font-family:'Noto Sans Telugu','Noto Sans',sans-serif;
background:linear-gradient(160deg,#0b2a6f,#0a1a4a);color:#fff;padding:70px;display:flex;flex-direction:column}
.top{display:flex;justify-content:space-between;align-items:center;margin-bottom:40px}
.brand{background:#ff8a00;font-weight:800;font-size:40px;padding:10px 28px;border-radius:50px}
.date{font-size:32px;opacity:.85}
h1{font-size:64px;margin-bottom:30px;color:#ffb347}
.item{display:flex;gap:24px;margin-bottom:26px;font-size:36px;line-height:1.55}
.num{flex:none;width:56px;height:56px;border-radius:50%;background:#ff8a00;font-weight:800;
text-align:center;line-height:56px;font-size:30px}
.tag{display:inline-block;font-size:24px;background:rgba(255,255,255,.15);padding:2px 14px;border-radius:20px}
.q{font-size:46px;line-height:1.6;margin-bottom:40px;font-weight:700}
.opt{background:rgba(255,255,255,.1);border-radius:20px;padding:22px 30px;font-size:38px;margin-bottom:22px}
.exp{font-size:30px;opacity:.85}
.foot{margin-top:auto;font-size:28px;opacity:.7;text-align:center}
.center{margin:auto;text-align:center}
.big{font-size:90px;font-weight:800;color:#ffb347;margin-bottom:20px}
"""

def e(x):
    return html.escape(str(x))

def top():
    return f"<div class='top'><div class='brand'>Daily GK</div><div class='date'>{TODAY}</div></div>"

def fetch_news():
    items = []
    for url in FEEDS:
        for en in feedparser.parse(url).entries[:10]:
            summ = re.sub(r"<[^>]+>", "", en.get("summary", ""))[:300]
            items.append(f"- {en.get('title','')}: {summ}")
    return "\n".join(items)

def generate(news):
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    r = client.models.generate_content(
        model=MODEL,
        contents=PROMPT.replace("{news}", news),
        config={"response_mime_type": "application/json"},
    )
    return json.loads(r.text)

def build_slides(d):
    slides = []
    ups = d["updates"]
    for i in range(0, len(ups), 4):
        rows = "".join(
            f"<div class='item'><div class='num'>{i+j+1}</div>"
            f"<div>{e(u['point'])}<br><span class='tag'>{e(u['exam'])}</span></div></div>"
            for j, u in enumerate(ups[i:i+4])
        )
        slides.append((f"updates_{i//4+1}",
            f"{top()}<h1>Current Affairs</h1>{rows}<div class='foot'>Quiz today at 3 PM 👉 Follow Daily GK</div>"))

    quiz = d["quiz"]
    slides.append(("quiz_0_title",
        f"{top()}<div class='center'><div class='big'>Daily GK Quiz</div>"
        f"<div style='font-size:42px'>{len(quiz)} Questions • Answers on the last slide</div></div>"))
    for i, q in enumerate(quiz):
        opts = "".join(f"<div class='opt'>{L[k]}) {e(o)}</div>" for k, o in enumerate(q["options"]))
        slides.append((f"quiz_{i+1}",
            f"{top()}<div class='q'>Q{i+1}. {e(q['q'])}</div>{opts}"))
    rows = "".join(
        f"<div class='item'><div class='num'>{i+1}</div><div>{L[q['answer']]}) {e(q['options'][q['answer']])}"
        f"<br><span class='exp'>{e(q['explanation'])}</span></div></div>"
        for i, q in enumerate(quiz)
    )
    slides.append(("quiz_9_answers", f"{top()}<h1>Answers</h1>{rows}"))
    return slides

def render(slides):
    os.makedirs(OUT, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1080, "height": 1350})
        for name, body in slides:
            pg.set_content(f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>")
            pg.screenshot(path=f"{OUT}/{name}.png")
        b.close()

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    data = generate(fetch_news())
    with open(f"{OUT}/data.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    render(build_slides(data))
    with open(f"{OUT}/caption.txt", "w", encoding="utf-8") as f:
        f.write(f"📚 Daily Current Affairs & GK – {TODAY}\n\nUPSC • SSC • APPSC\nFollow @dailygkon for daily updates\n\n"
                "#DailyGK #CurrentAffairs #UPSC #SSC #APPSC #GK")
