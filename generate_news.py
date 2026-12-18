import json
from pathlib import Path
from common import ROOT, OUT, generate_json, render_poster
from photo_search import find_photo

source = (ROOT / "sources/news.txt").read_text(encoding="utf-8").strip()
if not source or source.startswith("Paste the"):
    raise SystemExit("Add today's 12 PM source material to sources/news.txt first.")
data = generate_json("Create an accurate English current-affairs poster from this source. Preserve every important name, date, number and fact; do not add facts. Return JSON with keys title, body (short readable text), caption, photo_query. Source:\n" + source)
photo_bytes, attribution = find_photo(data.get("photo_query") or data.get("title") or "current affairs")
render_poster(data["title"], data["body"], OUT / "news_poster.png")
(OUT / "news.json").write_text(json.dumps({"content":data,"image_attribution":attribution},ensure_ascii=False,indent=2),encoding="utf-8")
(OUT / "news_caption.txt").write_text(data.get("caption",data["title"])+"\n\nDaily Gk @ dailygkon",encoding="utf-8")
print("News poster generated.")
