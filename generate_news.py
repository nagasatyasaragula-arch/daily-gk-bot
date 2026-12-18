"""Generate one separate approved-design poster for every distinct news item."""
import json
import re
from common import ROOT, OUT, generate_json, render_news_poster
from photo_search import find_photo

source = (ROOT / "sources/news.txt").read_text(encoding="utf-8").strip()
if not source or source.startswith("Paste the"):
    raise SystemExit("Add today's 12 PM source material to sources/news.txt first.")

prompt = """You are preparing a multi-story current-affairs news batch for Daily GK.
Read the complete source and split it into DISTINCT, independently publishable news stories.
Return ONLY valid JSON in this exact structure:
{
  "news_items": [
    {
      "category": "one of Economy/Trade, Banking/RBI, Polity/Law, International Relations, Science & Technology, Environment, Art/Culture/History",
      "subject": "UPSC / SSC / APPSC",
      "title": "short large headline for THIS story only",
      "summary": "one sentence with WHO / WHAT / WHEN / WHERE labels; use Not specified if absent",
      "visual_steps": ["three short factual labels for an unboxed diagram/timeline/flow"],
      "key_points": ["complete concise fact bullets for THIS story"],
      "capsule_label": "EXAM FOCUS or relevant label",
      "capsule_value": "one useful exam fact supported by THIS story",
      "caption": "social caption for THIS story",
      "photo_query": "specific image search query for THIS story"
    }
  ]
}
Rules:
- Create EXACTLY ONE news_items entry for each distinct news story in the source. If there are 3 distinct stories, return 3 entries, not one combined summary.
- Never merge unrelated stories. Never split one story into multiple entries merely because it has several facts.
- Preserve all material facts, proper nouns, acronyms, numbers, dates, article/act names and qualifiers. Do not invent or silently omit information.
- Each entry must contain only facts belonging to that story. Keep 3-5 concise but complete key_points.
- visual_steps must be factual and derived from that story, not generic filler.
- Summary must fit one line and use WHO / WHAT / WHEN / WHERE labels.
- capsule_value must be supported by that story; if no suitable fact exists, use a short exam-focus phrase without adding a fact.
- No invented figures, dates, locations, investments or claims.
- Keep titles concise enough for a poster. Captions should be distinct per story.
SOURCE MATERIAL:
""" + source

data = generate_json(prompt)
items = data.get("news_items") if isinstance(data, dict) else None
if not isinstance(items, list) or not items:
    raise ValueError("Gemini did not return a non-empty news_items list. No posts generated.")
if len(items) > 10:
    raise ValueError(f"Found {len(items)} news items; safety limit is 10 per run. Split the source batch.")

manifest = []
for index, item in enumerate(items, start=1):
    if not isinstance(item, dict) or not item.get("title"):
        raise ValueError(f"News item {index} is missing a title; refusing incomplete batch.")
    photo_bytes, attribution = find_photo(item.get("photo_query") or item["title"])
    image_name = f"news_{index:02d}.png"
    caption_name = f"news_{index:02d}_caption.txt"
    json_name = f"news_{index:02d}.json"
    render_news_poster(item, photo_bytes, OUT / image_name)
    caption = str(item.get("caption") or item["title"]).strip() + "\n\nDaily Gk @ dailygkon"
    (OUT / caption_name).write_text(caption, encoding="utf-8")
    (OUT / json_name).write_text(json.dumps({"content": item, "image_attribution": attribution}, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest.append({"index": index, "title": item["title"], "image": image_name, "caption": caption_name, "json": json_name})

(OUT / "news_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Generated {len(manifest)} separate Daily GK news posters:")
for entry in manifest:
    print(f"{entry['index']}. {entry['title']} -> {entry['image']}")
