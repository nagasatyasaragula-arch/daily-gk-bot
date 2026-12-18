import json
from common import ROOT, OUT, generate_json, render_news_poster
from photo_search import find_photo

source = (ROOT / "sources/news.txt").read_text(encoding="utf-8").strip()
if not source or source.startswith("Paste the"):
    raise SystemExit("Add today's 12 PM source material to sources/news.txt first.")

prompt = """Create one accurate English Daily GK current-affairs poster from the source below.
Return ONLY valid JSON with these keys:
{
  \"category\": \"one of Economy/Trade, Banking/RBI, Polity/Law, International Relations, Science & Technology, Environment, Art/Culture/History\",
  \"subject\": \"UPSC • SSC • APPSC\",
  \"title\": \"short large headline\",
  \"summary\": \"one sentence covering who/what/when/where\",
  \"visual_steps\": [\"3 short labels for a relevant unboxed diagram/timeline/flow\"],
  \"key_points\": [\"complete concise fact bullets\"],
  \"capsule_label\": \"EXAM FOCUS or relevant label\",
  \"capsule_value\": \"one useful key statistic/provision/year/HQ/capital/currency/exam fact supported by source\",
  \"caption\": \"social caption\",
  \"photo_query\": \"specific photo search query\"
}
Rules: Preserve every material fact, proper noun, acronym, number, date, article, act, case name and qualifier from the source. Do not invent or silently omit information. Group related facts into 3-5 concise but complete key_points without losing details. If source contains multiple distinct news items, cover each. visual_steps must be a factual 3-stage flow/timeline/relationship derived from the source, not generic labels. The summary must fit one line and use WHO / WHAT / WHEN / WHERE labels; write Not specified for any missing detail. capsule_value must be supported by source; otherwise use a short exam-focus phrase without adding a new fact. Never invent numbers, dates, investments, locations or claims. Do not put hashtags or footer in title/body; footer is added by the renderer.
SOURCE:\n""" + source

data = generate_json(prompt)
photo_bytes, attribution = find_photo(data.get("photo_query") or data.get("title") or "current affairs")
render_news_poster(data, photo_bytes, OUT / "news_poster.png")
(OUT / "news.json").write_text(json.dumps({"content":data,"image_attribution":attribution},ensure_ascii=False,indent=2),encoding="utf-8")
(OUT / "news_caption.txt").write_text(data.get("caption",data["title"])+"\n\nDaily Gk @ dailygkon",encoding="utf-8")
print("News poster generated using the Daily GK News Design Master Prompt.")
