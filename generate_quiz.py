import json
import shutil
from common import ROOT, OUT, generate_json, render_poster

source = (ROOT / "sources/quiz_source.txt").read_text(encoding="utf-8").strip()
if not source or source.startswith("Paste the"):
    raise SystemExit("Add the independent 3 PM quiz source to sources/quiz_source.txt first.")

data = generate_json(
    "Create exactly 10 exam-standard MCQs for UPSC, SSC and APPSC from ONLY this source. "
    "English. Each item must have question, four options, answer_index (0-3), "
    "explanation, photo_query. Do not invent facts. "
    "Return JSON object {title, questions:[...], caption}. Source:\n" + source
)
questions = data.get("questions", [])
if len(questions) != 10:
    raise ValueError(f"Expected exactly 10 questions, received {len(questions)}")
for i, q in enumerate(questions, 1):
    if len(q.get("options", [])) != 4 or q.get("answer_index") not in range(4):
        raise ValueError(f"Question {i} must have 4 options and answer_index 0-3")

# Up to 9 question slides per post; answer key is always a separate final post.
posts_dir = OUT / "quiz_posts"
if posts_dir.exists():
    shutil.rmtree(posts_dir)
posts_dir.mkdir(parents=True, exist_ok=True)
question_posts = []
for start in range(0, len(questions), 9):
    post_no = start // 9 + 1
    batch = questions[start:start + 9]
    post_dir = posts_dir / f"post_{post_no:02d}_questions"
    post_dir.mkdir(parents=True, exist_ok=True)
    slide_files = []
    for offset, q in enumerate(batch):
        q_no = start + offset + 1
        body = q["question"] + "\n\n" + "\n".join(
            f"{chr(65+j)}. {option}" for j, option in enumerate(q["options"])
        )
        filename = f"question_{q_no:02d}.png"
        render_poster(f"QUESTION {q_no}/{len(questions)}", body,
                      post_dir / filename, accent="#28705f")
        slide_files.append(filename)
    caption = (
        f"{data.get('title', 'Daily GK Quiz')} — Questions {start+1}-{start+len(batch)} "
        f"of {len(questions)} (Part {post_no}).\n\n"
        "Comment your answers. Answer key will be posted after all questions.\n\n"
        "Daily Gk @ dailygkon"
    )
    (post_dir / "caption.txt").write_text(caption, encoding="utf-8")
    question_posts.append({
        "post_number": post_no, "type": "questions",
        "question_start": start + 1, "question_end": start + len(batch),
        "slides": slide_files, "caption_file": "caption.txt"
    })

answer_no = len(question_posts) + 1
answer_dir = posts_dir / f"post_{answer_no:02d}_answer_key"
answer_dir.mkdir(parents=True, exist_ok=True)
answers = "\n".join(
    f"Q{i}. {chr(65+q['answer_index'])} — {q.get('explanation', '')}"
    for i, q in enumerate(questions, 1)
)
render_poster("ANSWER KEY", answers, answer_dir / "answer_key.png", accent="#28705f")
(answer_dir / "caption.txt").write_text(
    f"{data.get('title', 'Daily GK Quiz')} — Complete Answer Key ({len(questions)} questions).\n\n"
    "Daily Gk @ dailygkon", encoding="utf-8"
)
manifest = {
    "title": data.get("title", "Daily GK Quiz"),
    "total_questions": len(questions),
    "questions_per_post": 9,
    "question_posts": question_posts,
    "final_answer_key_post": {
        "post_number": answer_no, "type": "answer_key",
        "slides": ["answer_key.png"], "caption_file": "caption.txt"
    },
    "publishing_status": "generated_only_not_published"
}
(posts_dir / "manifest.json").write_text(
    json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
)
(OUT / "quiz.json").write_text(
    json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
)
print(f"Quiz generated: {len(question_posts)} question post(s), up to 9 slides each, then final answer-key post.")
print(f"See {posts_dir / 'manifest.json'} for exact post order.")
print("Generation only: Meta auto-publishing is not connected yet.")
