import json
from common import ROOT, OUT, generate_json, render_poster
from photo_search import find_photo

source = (ROOT / "sources/quiz_source.txt").read_text(encoding="utf-8").strip()
if not source or source.startswith("Paste the"):
    raise SystemExit("Add the independent 3 PM quiz source to sources/quiz_source.txt first.")
data = generate_json("Create exactly 10 exam-standard MCQs for UPSC, SSC and APPSC from ONLY this source. English. Each item must have question, four options, answer_index (0-3), explanation, photo_query. Do not invent facts. Return JSON object {title, questions:[...], caption}. Source:\n" + source)
questions = data.get("questions",[])
if len(questions) != 10:
    raise ValueError(f"Expected exactly 10 questions, received {len(questions)}")
for i,q in enumerate(questions,1):
    if len(q.get("options",[])) != 4 or q.get("answer_index") not in range(4):
        raise ValueError(f"Question {i} must have 4 options and answer_index 0-3")
    render_poster(f"QUESTION {i}/10", q["question"]+"\n\n"+"\n".join(f"{chr(65+j)}. {v}" for j,v in enumerate(q["options"])), OUT / f"quiz_{i:02d}.png", accent="#28705f")
answers = "\n".join(f"Q{i}. {chr(65+q['answer_index'])} — {q.get('explanation','')}" for i,q in enumerate(questions,1))
render_poster("ANSWER KEY", answers, OUT / "quiz_11_answer_key.png", accent="#28705f")
(OUT / "quiz.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
(OUT / "quiz_caption.txt").write_text(data.get("caption",data.get("title","Daily GK Quiz"))+"\n\nDaily Gk @ dailygkon",encoding="utf-8")
print("Quiz carousel generated: 10 questions + final answer key.")
