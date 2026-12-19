#!/usr/bin/env python3
"""Daily Gk: create and publish branded quiz carousels.

Each carousel contains a cover, up to 7 question slides, and one
final answers-and-explanations slide. Captions never reveal answers.
"""

import datetime as dt
import glob
import json
import os
import re
import sys
import time

import requests
from PIL import Image, ImageDraw, ImageFont, features


IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
NOW = dt.datetime.now(IST)
TODAY = os.getenv("QUIZ_DATE") or (NOW.date() - dt.timedelta(days=1)).isoformat()

OUT_DIR = os.path.join("public_images", TODAY)
QUIZ_JSON = os.path.join(OUT_DIR, "quiz.json")

GRAPH = "https://graph.facebook.com/v26.0"

W, H = 1080, 1350

NAVY = (8, 35, 82)
NAVY2 = (15, 57, 116)
YELLOW = (255, 205, 35)
WHITE = (255, 255, 255)
INK = (13, 32, 65)
PAPER = (255, 251, 239)
BORDER = (198, 211, 228)

INSTAGRAM_CAPTION_LIMIT = 2200


TELUGU_FONT = os.getenv("TELUGU_FONT") or next(iter(
    [p for pat in [
        "/usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansTelugu*.ttf",
        "/usr/share/fonts/**/NotoSansTelugu*.ttf",
        "fonts/*Telugu*.ttf",
    ] for p in sorted(glob.glob(pat))]), None)

HINDI_FONT = next(iter(
    [p for pat in [
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/**/NotoSansDevanagari*.ttf",
        "fonts/*Devanagari*.ttf",
    ] for p in sorted(glob.glob(pat))]), None)

LATIN_FONT = next(iter(
    [p for pat in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/**/DejaVuSans-Bold.ttf",
    ] for p in sorted(glob.glob(pat))]), None)


def font(path, size):
    if not path:
        return ImageFont.load_default()

    layout = (
        ImageFont.Layout.RAQM
        if features.check("raqm")
        else ImageFont.Layout.BASIC
    )

    return ImageFont.truetype(
        path,
        size,
        layout_engine=layout
    )


def te(size):
    if not TELUGU_FONT:
        raise RuntimeError(
            "Telugu font not found. Install Noto Sans Telugu or set TELUGU_FONT."
        )
    if not features.check("raqm"):
        raise RuntimeError(
            "Pillow RAQM support is required for correct Telugu text shaping."
        )
    return ImageFont.truetype(
        TELUGU_FONT,
        size,
        layout_engine=ImageFont.Layout.RAQM
    )


def en(size):
    return font(LATIN_FONT, size)


def is_telugu(text):
    return any(
        "\u0c00" <= ch <= "\u0c7f"
        for ch in str(text)
    )


def text_font(text, size):
    value = str(text)
    if is_telugu(value):
        return te(size)
    if any("\u0900" <= ch <= "\u097f" for ch in value) and HINDI_FONT:
        return font(HINDI_FONT, size)
    return en(size)


def _script_for_char(ch):
    cp = ord(ch)
    if 0x0C00 <= cp <= 0x0C7F:
        return "te"
    if 0x0900 <= cp <= 0x097F:
        return "hi"
    if ch.isascii() and (ch.isalnum() or ch in " .,;:!?%+-/&()[]'\"@#"):
        return "en"
    return None


def mixed_text_runs(text, size):
    """Split mixed-script text into shaped runs with a font that has the glyphs."""
    runs = []
    current_script = None
    current = ""
    last_script = "en"
    for ch in str(text):
        script = _script_for_char(ch)
        if script is None:
            script = current_script or last_script
        if current and script != current_script:
            runs.append((current_script, current))
            current = ""
        current_script = script
        current += ch
        last_script = script
    if current:
        runs.append((current_script, current))

    result = []
    for script, value in runs:
        if script == "te":
            fnt = te(size)
        elif script == "hi" and HINDI_FONT:
            fnt = font(HINDI_FONT, size)
        else:
            fnt = en(size)
        result.append((value, fnt))
    return result


def mixed_textlength(draw, text, fnt):
    size = getattr(fnt, "size", 32)
    return sum(draw.textlength(run, font=run_font)
               for run, run_font in mixed_text_runs(text, size))


def draw_mixed_text(draw, xy, text, fnt, fill=INK):
    """Draw mixed Telugu/Latin/Hindi text with per-script fonts and RAQM shaping."""
    x, y = xy
    size = getattr(fnt, "size", 32)
    for run, run_font in mixed_text_runs(text, size):
        draw.text((x, y), run, font=run_font, fill=fill)
        x += draw.textlength(run, font=run_font)
    return x


def quiz_language(quiz):
    sample = []
    for q in quiz.get("questions", []):
        sample.extend([q.get("q", ""), *q.get("options", []), q.get("explanation", "")])
    text = " ".join(map(str, sample))
    te_count = sum("\u0c00" <= ch <= "\u0c7f" for ch in text)
    hi_count = sum("\u0900" <= ch <= "\u097f" for ch in text)
    en_count = sum(ch.isascii() and ch.isalpha() for ch in text)
    # Ignore short Latin fragments such as option labels, Roman numerals,
    # common abbreviations, and exam codes when deciding the main language.
    native_count = te_count + hi_count
    if te_count and hi_count:
        return "multi"
    if te_count:
        return "multi" if en_count >= max(12, te_count * 0.35) else "te"
    if hi_count:
        return "multi" if en_count >= max(12, hi_count * 0.35) else "hi"
    return "en"


def split_conditions(text):
    """Split inline numbered conditions like '1. ... 2. ...' onto separate lines."""
    s = str(text)
    # Match ' 1. ' or ' 2. ' (or start '1. ') when at least 1. and 2. exist
    if re.search(r'(?:^|\s)1\.\s+', s) and re.search(r'\s+2\.\s+', s):
        s = re.sub(r'\s+(?=\d+\.\s+)', '\n', s.strip())
    return s


def wrap_text(draw, text, fnt, max_width):
    paragraphs = split_conditions(text).split("\n")
    lines = []

    for para in paragraphs:
        words = para.split()
        if not words:
            continue
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if (
                not current
                or mixed_textlength(draw, candidate, fnt) <= max_width
            ):
                current = candidate
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)

    return lines or [""]


def rounded(draw, xy, radius, fill, outline=None, width=1):
    draw.rounded_rectangle(
        xy,
        radius=radius,
        fill=fill,
        outline=outline,
        width=width
    )


def header(draw, slide_no, total_slides, section="DAILY GK QUIZ", show_section=True):
    # Clean full-bleed header bar with safe padding
    rounded(draw, (32, 28, W - 32, 188), 32, NAVY)

    # GK badge
    rounded(draw, (54, 48, 206, 168), 22, YELLOW)
    draw.text((78, 69), "GK", font=en(56), fill=NAVY)

    # Centered brand wordmark: Daily Gk (inside header safe area between badge and pill)
    brand_f = en(60)
    w_daily = draw.textlength("Daily", font=brand_f)
    w_gap = draw.textlength(" ", font=brand_f)
    w_gk = draw.textlength("Gk", font=brand_f)
    brand_total = w_daily + w_gap + w_gk
    brand_x = (W - brand_total) / 2
    draw.text((brand_x, 54), "Daily", font=brand_f, fill=WHITE)
    draw.text((brand_x + w_daily + w_gap, 54), "Gk", font=brand_f, fill=YELLOW)


    # Slide counter pill with generous right safe margin
    pill_text = f"{slide_no}/{total_slides}"
    pf = en(26)
    pw = draw.textlength(pill_text, font=pf)
    pill_w = max(104, int(pw + 42))
    px1 = W - 52 - pill_w
    px2 = W - 52
    rounded(draw, (px1, 44, px2, 102), 28, (4, 22, 56), outline=(255, 205, 35), width=2)
    draw.text((px1 + (pill_w - pw) / 2, 57), pill_text, font=pf, fill=WHITE)

    if show_section and section:
        rounded(draw, (84, 214, W - 84, 294), 28, YELLOW)
        sf = en(34)
        sw = draw.textlength(section, font=sf)
        draw.text(((W - sw) / 2, 234), section, font=sf, fill=INK)


def extract_important_keywords(text, explicit_keywords=None, limit=3):
    """Pick meaningful domain/exam keywords (supports English, Telugu, Hindi)."""
    if explicit_keywords:
        cleaned = [str(k).strip() for k in explicit_keywords if str(k).strip()]
        if cleaned:
            return cleaned[:limit]

    stop_en = {
        "which", "what", "when", "where", "who", "whom", "whose", "why", "how",
        "the", "and", "for", "from", "with", "into", "that", "this", "these",
        "those", "does", "did", "was", "were", "are", "is", "has", "have",
        "had", "part", "under", "about", "according", "following", "statement",
        "statements", "correct", "incorrect", "true", "false", "among", "between",
        "first", "second", "third", "year", "years", "date", "day"
    }
    stop_te = {
        "ఏది", "ఏవి", "ఎవరు", "ఎక్కడ", "ఎప్పుడు", "ఎందుకు", "ఎలా", "ఏమిటి",
        "మరియు", "లేదా", "గురించి", "ప్రకారం", "క్రింది", "కింది", "వాటిలో",
        "సరైనది", "సరికానిది", "కానిది", "ఉన్న", "ఉంది", "ఉన్నారు", "అని", "లో"
    }
    stop_hi = {
        "कौन", "क्या", "कब", "कहाँ", "किसने", "क्यों", "कैसे", "और", "या",
        "के", "की", "का", "में", "से", "को", "है", "हैं", "था", "थे", "लिए",
        "अनुसार", "निम्नलिखित", "सही", "गलत"
    }

    tokens = re.findall(r"[\w\u0c00-\u0c7f\u0900-\u097f-]+", str(text))
    scored = []
    seen = set()
    for tok in tokens:
        low = tok.casefold().strip("-_")
        if not low or low in seen:
            continue
        seen.add(low)
        if low in stop_en or tok in stop_te or tok in stop_hi:
            continue
        if tok.isdigit() and len(tok) != 4:
            continue

        score = 0
        # Acronym / exam / constitutional / code token (e.g., GDP, RBI, Article, 42nd)
        if tok.isupper() and 2 <= len(tok) <= 8:
            score += 6
        if re.search(r"\d", tok):
            score += 4
        if tok[:1].isupper() and len(tok) >= 4:
            score += 3
        if is_telugu(tok) and len(tok) >= 4:
            score += 4
        if len(tok) >= 6:
            score += 2
        if score >= 4:
            scored.append((score, len(tok), tok))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [tok for _, _, tok in scored[:limit]]


def draw_question_text(draw, text, fnt, x, y, max_width, line_height, keywords=None):
    """Draw complete shaped text lines with script-aware fonts and highlights."""
    formatted_text = split_conditions(text)
    selected_keywords = extract_important_keywords(formatted_text, keywords, limit=3)
    keyword_set = {str(k).casefold() for k in selected_keywords if str(k).strip()}

    paragraphs = formatted_text.split("\n")
    lines = []
    for para in paragraphs:
        words = para.split()
        if not words:
            continue
        current = []
        current_text = ""
        for word in words:
            candidate = f"{current_text} {word}".strip()
            if current and mixed_textlength(draw, candidate, fnt) > max_width:
                lines.append(current)
                current = [word]
                current_text = word
            else:
                current.append(word)
                current_text = candidate
        if current:
            lines.append(current)

    for line_words in lines:
        line_text = " ".join(line_words)
        for index, word in enumerate(line_words):
            clean = word.strip('.,?!:;()[]{}"\'').casefold()
            if clean in keyword_set or any(k in clean for k in keyword_set if len(k) >= 5):
                prefix = " ".join(line_words[:index])
                before = (prefix + " ") if prefix else ""
                word_start = mixed_textlength(draw, before, fnt)
                word_width = mixed_textlength(draw, word, fnt)
                rounded(
                    draw,
                    (x + word_start - 5, y + 2, x + word_start + word_width + 5, y + line_height - 4),
                    10,
                    (255, 224, 102)
                )
        draw_mixed_text(draw, (x, y), line_text, fnt, fill=INK)
        y += line_height
    return y


def question_slide(q, question_no, total_questions, slide_no, total_slides, topic="General Knowledge"):
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)

    # Subtle top accent bar (no harsh outer border)
    d.rectangle((0, 0, W, 12), fill=NAVY)
    header(d, slide_no, total_slides, section="DAILY GK QUIZ", show_section=True)

    visual_path = q.get("visual")
    if not visual_path:
        topic_key = "".join(ch.lower() if ch.isalnum() else "_" for ch in str(topic)).strip("_")
        for ext in ("jpg", "jpeg", "png", "webp"):
            candidate = os.path.join("visuals", f"{topic_key}.{ext}")
            if os.path.isfile(candidate):
                visual_path = candidate
                break
    has_visual = bool(visual_path and os.path.isfile(str(visual_path)))
    question_width = 530 if has_visual else 760

    q_text = split_conditions(q["q"])
    qfont = text_font(q_text, 44)
    q_lines = wrap_text(d, q_text, qfont, question_width)

    while len(q_lines) > 6 and qfont.size > 30:
        qfont = text_font(q_text, qfont.size - 3)
        q_lines = wrap_text(d, q_text, qfont, question_width)

    line_h = int(qfont.size * 1.38)
    q_text_height = len(q_lines) * line_h
    card_top = 322
    card_bottom = max(530, card_top + 32 + q_text_height + 28)
    if has_visual:
        card_bottom = max(card_bottom, card_top + 215)

    # Question card container (dynamic height so conditions never overflow)
    rounded(d, (44, card_top, W - 44, card_bottom), 30, WHITE, outline=BORDER, width=3)
    d.ellipse((68, card_top + 30, 198, card_top + 160), fill=NAVY)
    q_badge = f"Q{question_no}"
    qbf = en(42)
    qbw = d.textlength(q_badge, font=qbf)
    d.text((133 - qbw / 2, card_top + 67), q_badge, font=qbf, fill=YELLOW)

    y = card_top + 28
    y = draw_question_text(
        d, q_text, qfont, 224, y, question_width, line_h,
        q.get("highlight_keywords", [])
    )
    if has_visual:
        try:
            visual = Image.open(visual_path).convert("RGB")
            visual.thumbnail((180, 165), Image.Resampling.LANCZOS)
            vx, vy = 815, card_top + 28
            d.rounded_rectangle((vx - 5, vy - 5, vx + 185, vy + 170), radius=18, fill=PAPER, outline=BORDER, width=2)
            img.paste(visual, (vx + (180 - visual.width) // 2, vy + (165 - visual.height) // 2))
        except (OSError, ValueError):
            print(f"Warning: could not load question visual: {visual_path}")

    options = q["options"]
    opt_start_y = card_bottom + 24
    opt_size = 40

    while opt_size > 28:
        wrapped = [
            wrap_text(d, opt, text_font(opt, opt_size), 750)
            for opt in options
        ]
        heights = [
            max(80, len(lines) * int(opt_size * 1.38) + 28)
            for lines in wrapped
        ]
        if opt_start_y + sum(heights) + 20 * 3 <= 1218:
            break
        opt_size -= 2

    gap = 20 if opt_start_y + sum(heights) + 20 * 3 <= 1218 else 14
    oy = opt_start_y
    for letter, option, lines, box_h in zip("ABCD", options, wrapped, heights):
        ofont = text_font(option, opt_size)
        rounded(d, (56, oy, W - 56, oy + box_h), 26, WHITE, outline=BORDER, width=3)
        rounded(d, (56, oy + 12, 68, oy + box_h - 12), 6, NAVY)
        d.ellipse((84, oy + box_h // 2 - 28, 144, oy + box_h // 2 + 28), fill=NAVY)
        lf = en(32)
        lw = d.textlength(letter, font=lf)
        d.text((114 - lw / 2, oy + box_h // 2 - 20), letter, font=lf, fill=WHITE)

        ty = oy + max(12, (box_h - len(lines) * int(opt_size * 1.38)) // 2)
        for line in lines:
            draw_mixed_text(d, (172, ty), line, ofont, fill=INK)
            ty += int(opt_size * 1.38)
        oy += box_h + gap

    rounded(d, (210, 1236, W - 210, 1304), 28, YELLOW)
    footer = (
        "ఆలోచించి సమాధానం చెప్పండి!" if is_telugu(q.get("q", ""))
        else "सोचें और जवाब दें!" if any("\u0900" <= ch <= "\u097f" for ch in str(q.get("q", "")))
        else "Think & Answer!"
    )
    ff = text_font(footer, 32)
    fw = mixed_textlength(d, footer, ff)
    draw_mixed_text(d, ((W - fw) / 2, 1251), footer, ff, fill=INK)

    return img


def cta_slide(part_no, total_parts, slide_no, total_slides, language="en"):
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    header(d, slide_no, total_slides, section="DAILY GK", show_section=True)

    if language == "te":
        title = "సమాధానాలు & వివరణలు"
        title2 = "చివరి స్లైడ్‌లో ఉన్నాయి"
        lines = ["ANSWER KEY", "వివరణల కోసం ఈ చివరి స్లైడ్ చూడండి"]
    elif language == "hi":
        title = "उत्तर और व्याख्या"
        title2 = "आखिरी स्लाइड पर देखें"
        lines = ["ANSWER KEY", "व्याख्या इसी स्लाइड पर है"]
    else:
        title = "Answers & Explanations"
        title2 = "On This Final Slide"
        lines = ["ANSWER KEY", "Read the explanations below"]

    f1 = text_font(title, 72)
    w1 = mixed_textlength(d, title, f1)
    draw_mixed_text(d, ((W - w1) / 2, 470), title, f1, fill=WHITE)

    f2 = text_font(title2, 70)
    w2 = mixed_textlength(d, title2, f2)
    draw_mixed_text(d, ((W - w2) / 2, 572), title2, f2, fill=YELLOW)

    rounded(d, (84, 775, W - 84, 1025), 36, YELLOW)
    yy = 832 if language == "en" else 814
    for line in lines:
        ff = text_font(line, 42)
        ww = mixed_textlength(d, line, ff)
        draw_mixed_text(d, ((W - ww) / 2, yy), line, ff, fill=NAVY)
        yy += 64

    rounded(d, (180, 1110, W - 180, 1236), 34, NAVY2, outline=YELLOW, width=3)
    brand = "Daily Gk"
    bw = d.textlength(brand, font=en(46))
    d.text(((W - bw) / 2, 1126), brand, font=en(46), fill=WHITE)
    sub = "@Daily Gk"
    sw = d.textlength(sub, font=en(26))
    d.text(((W - sw) / 2, 1188), sub, font=en(26), fill=YELLOW)

    if total_parts > 1:
        part = f"Part {part_no}/{total_parts}"
        pw = d.textlength(part, font=en(28))
        d.text(((W - pw) / 2, 692), part, font=en(28), fill=WHITE)

    return img


def cover_slide(quiz, part_no, total_parts, slide_no, total_slides):
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)

    # Clean full-bleed navy canvas with soft ambient glow accents (no harsh border)
    d.ellipse((-120, 260, 420, 800), fill=(14, 48, 106))
    d.ellipse((680, 760, 1220, 1300), fill=(14, 48, 106))

    header(d, slide_no, total_slides, section="", show_section=False)

    # Hero card
    rounded(d, (56, 250, W - 56, 980), 38, NAVY2, outline=(66, 102, 160), width=3)

    # Visual hook badge
    rounded(d, (335, 305, W - 335, 372), 34, (36, 78, 148))
    hook_badge = "DAILY CHALLENGE"
    hbf = en(26)
    hbw = d.textlength(hook_badge, font=hbf)
    d.text(((W - hbw) / 2, 324), hook_badge, font=hbf, fill=YELLOW)

    title = str(quiz.get("title") or quiz.get("topic") or "General Knowledge")
    lang = quiz_language(quiz)
    if lang == "te" and not is_telugu(title):
        title = "జనరల్ నాలెడ్జ్"
    elif lang == "hi" and not any("\u0900" <= c <= "\u097f" for c in title):
        title = "सामान्य ज्ञान"

    f = text_font(title, 76)
    lines = wrap_text(d, title, f, 840)
    while len(lines) > 2 and f.size > 46:
        f = text_font(title, f.size - 4)
        lines = wrap_text(d, title, f, 840)

    y = 435
    for line in lines:
        width = mixed_textlength(d, line, f)
        draw_mixed_text(d, ((W - width) / 2, y), line, f, fill=YELLOW)
        y += int(f.size * 1.32)

    # Accent divider
    d.line((290, y + 18, W - 290, y + 18), fill=YELLOW, width=5)

    # Requested Telugu hook (removed "మీ GK పరిజ్ఞానాన్ని పరీక్షించుకోండి!")
    hook_line = "రోజుకో GK క్విజ్ — ఆన్సర్ కామెంట్ చేయండి!"
    hf = text_font(hook_line, 40)
    wrapped_hook = wrap_text(d, hook_line, hf, 860)
    hy = y + 54
    for hline in wrapped_hook:
        hw = mixed_textlength(d, hline, hf)
        draw_mixed_text(d, ((W - hw) / 2, hy), hline, hf, fill=WHITE)
        hy += int(hf.size * 1.38)

    # Swipe CTA pill inside safe card zone
    rounded(d, (295, 855, W - 295, 926), 35, YELLOW)
    cta_txt = "SWIPE TO PLAY  →"
    cf = en(30)
    cw = d.textlength(cta_txt, font=cf)
    d.text(((W - cw) / 2, 873), cta_txt, font=cf, fill=INK)

    if total_parts > 1:
        part = f"Part {part_no}/{total_parts}"
        pw = d.textlength(part, font=en(32))
        d.text(((W - pw) / 2, 1020), part, font=en(32), fill=YELLOW)

    # Safe-zone handle
    handle = "@Daily Gk"
    hw = d.textlength(handle, font=en(34))
    d.text(((W - hw) / 2, 1140), handle, font=en(34), fill=WHITE)
    return img


def answers_slide(questions, start_number, part_no, total_parts, slide_no, total_slides, answer_part=1, total_answer_parts=1):
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 12), fill=NAVY)
    sec = "ANSWER KEY & EXPLANATIONS"
    if total_answer_parts > 1:
        sec = f"ANSWERS & EXPLANATIONS ({answer_part}/{total_answer_parts})"
    header(d, slide_no, total_slides, section=sec, show_section=True)

    all_text = " ".join(
        str(q.get("q", "")) + " " + " ".join(map(str, q.get("options", []))) + " " + str(q.get("explanation", ""))
        for q in questions
    )
    if is_telugu(all_text):
        lang = "te"
    elif any("\u0900" <= ch <= "\u097f" for ch in all_text):
        lang = "hi"
    else:
        lang = "en"

    title = {"te": "సమాధానాలు & వివరణలు", "hi": "उत्तर और व्याख्या"}.get(lang, "Answers & Explanations")
    if total_answer_parts > 1:
        title = f"{title} — {answer_part}/{total_answer_parts}"
    tf = text_font(title, 42)
    draw_mixed_text(d, (64, 322), title, tf, fill=NAVY)
    d.line((64, 378, W - 64, 378), fill=BORDER, width=3)

    # Spacious cards so explanations are never cramped
    y = 404
    card_gap = 22
    bottom_limit = 1230
    count = max(1, len(questions))
    avail_h = bottom_limit - y - card_gap * (count - 1)
    max_card_h = avail_h // count

    for i, q in enumerate(questions):
        n = start_number + i
        letter = "ABCD"[q["answer_index"]]
        answer = str(q["options"][q["answer_index"]])
        explanation = str(q["explanation"])

        heading = f"Q{n}. {letter}) {answer}"
        h_font_size = 30 if count <= 4 else 27
        e_font_size = 27 if count <= 4 else 24

        hf = text_font(heading, h_font_size)
        ef = text_font(explanation, e_font_size)

        h_lines = wrap_text(d, heading, hf, 910)
        e_lines = wrap_text(d, explanation, ef, 910)

        h_lh = int(h_font_size * 1.35)
        e_lh = int(e_font_size * 1.42)
        needed_h = 28 + len(h_lines) * h_lh + 10 + len(e_lines) * e_lh + 24

        # Shrink slightly only if needed to fit safely
        while needed_h > max_card_h and e_font_size > 19:
            e_font_size -= 1
            h_font_size = max(22, h_font_size - 1)
            hf = text_font(heading, h_font_size)
            ef = text_font(explanation, e_font_size)
            h_lines = wrap_text(d, heading, hf, 910)
            e_lines = wrap_text(d, explanation, ef, 910)
            h_lh = int(h_font_size * 1.32)
            e_lh = int(e_font_size * 1.38)
            needed_h = 28 + len(h_lines) * h_lh + 10 + len(e_lines) * e_lh + 24

        card_h = min(max_card_h, max(120, needed_h))
        rounded(d, (56, y, W - 56, y + card_h), 24, WHITE, outline=BORDER, width=3)
        rounded(d, (56, y + 14, 70, y + card_h - 14), 7, NAVY)

        ty = y + 18
        for line in h_lines:
            draw_mixed_text(d, (92, ty), line, hf, fill=NAVY)
            ty += h_lh
        ty += 8
        for line in e_lines:
            draw_mixed_text(d, (92, ty), line, ef, fill=INK)
            ty += e_lh

        y += card_h + card_gap

    if total_parts > 1:
        part = f"Part {part_no}/{total_parts}"
        d.text((W - 230, 1255), part, font=en(25), fill=NAVY2)
    return img


def validate_quiz(quiz):
    questions = quiz.get("questions")

    if not isinstance(questions, list) or not questions:
        raise ValueError(
            "JSONలో కనీసం ఒక question ఉండాలి."
        )

    for i, q in enumerate(questions, 1):
        if not isinstance(q, dict) or not str(q.get("q", "")).strip():
            raise ValueError(
                f"Q{i}: question text missing."
            )

        opts = q.get("options")

        if (
            not isinstance(opts, list)
            or len(opts) != 4
            or not all(str(x).strip() for x in opts)
        ):
            raise ValueError(
                f"Q{i}: exactly 4 non-empty options are required."
            )

        idx = q.get("answer_index")

        if (
            not isinstance(idx, int)
            or isinstance(idx, bool)
            or not 0 <= idx < 4
        ):
            raise ValueError(
                f"Q{i}: answer_index must be 0, 1, 2, or 3."
            )

        if not str(q.get("explanation", "")).strip():
            raise ValueError(
                f"Q{i}: explanation is required."
            )

    quiz.setdefault("content_type", "Daily Quiz")
    quiz.setdefault("topic", "General Knowledge")
    quiz.setdefault("exams", [])
    return quiz


def build_caption(quiz, batch, total_parts):
    """Create a concise, answer-free caption matching the quiz language/topic."""
    lang = quiz_language(quiz)
    topic = str(quiz.get("topic") or quiz.get("category") or "General Knowledge").strip()
    content_type = str(quiz.get("content_type") or "Daily Quiz").strip()
    exams = quiz.get("exams") or []
    part_line = f"\n\n📚 Part {batch['part']}/{total_parts}" if total_parts > 1 else ""

    topic_map = {
        "polity": ["#IndianPolity", "#Constitution"],
        "constitution": ["#IndianPolity", "#Constitution"],
        "history": ["#IndianHistory", "#HistoryGK"],
        "geography": ["#Geography", "#GeographyGK"],
        "economy": ["#IndianEconomy", "#EconomyGK"],
        "environment": ["#Environment", "#EnvironmentGK"],
        "science": ["#ScienceGK", "#GeneralScience"],
        "sports": ["#SportsGK", "#SportsCurrentAffairs"],
        "current affairs": ["#CurrentAffairs", "#DailyCurrentAffairs"],
        "banking": ["#BankingAwareness", "#BankingExams"],
    }
    topic_tags = []
    for key, values in topic_map.items():
        if key in topic.casefold():
            topic_tags.extend(values)

    # Mention exams only when explicitly supplied and relevant by the quiz author.
    exam_label = {"te": "🎯 ఉపయోగకరమైన పరీక్షలు", "hi": "🎯 उपयोगी परीक्षाएँ"}.get(lang, "🎯 Relevant exams")
    exam_line = ("\n\n" + exam_label + ": " + ", ".join(map(str, exams[:5]))) if exams else ""
    kind = content_type.casefold()

    if lang == "te":
        hooks = {
            "current": f"📰 ఈ అంశంపై మీ అవగాహన ఎంత? క్విజ్‌తో పరీక్షించుకోండి!",
            "static": f"🧠 {topic}పై మీ పట్టు ఎంత బలంగా ఉంది?",
            "polity": f"📜 భారత రాజ్యాంగ అంశాలపై మీ జ్ఞానాన్ని పరీక్షించుకోండి!",
            "history": f"🏛️ చరిత్రపై మీకు ఎంత తెలుసో చూద్దాం!",
            "geography": f"🌍 భౌగోళిక అంశాలపై మీ GKను పరీక్షించుకోండి!",
            "economy": f"💹 ఆర్థిక అంశాలపై మీ అవగాహనను పరీక్షించుకోండి!",
        }
        hook = next((v for k, v in hooks.items() if k in kind or k in topic.casefold()), "🧠 ఈరోజు క్విజ్‌లో మీరు పూర్తి స్కోర్ సాధించగలరా?")
        intro = f"{topic}కు సంబంధించిన ప్రశ్నలతో మీ జ్ఞానాన్ని పునశ్చరణ చేసుకోండి."
        swipe = "👉 అన్ని slides swipe చేయండి. సమాధానాలు, వివరణలు చివరి slide‌లో మాత్రమే ఉన్నాయి."
        ctas = "💬 మీ స్కోర్‌ను కామెంట్ చేయండి.\n📌 రివిజన్ కోసం సేవ్ చేసుకోండి.\n📤 మీ study partners‌తో షేర్ చేయండి.\n➕ మరిన్ని quizzes కోసం @Daily Gk ను Follow చేయండి."
        tags = ["#DailyGK", "#TeluguGK", "#TeluguQuiz", "#CompetitiveExams", "#APPSC", "#TSPSC", "#GKQuiz"]
    elif lang == "hi":
        hook = f"🧠 {topic} पर आपकी तैयारी कितनी मजबूत है? क्विज़ में आज़माएँ!"
        intro = f"इस क्विज़ के साथ अपनी सामान्य ज्ञान की तैयारी दोहराएँ।"
        swipe = "👉 सभी स्लाइड्स स्वाइप करें। उत्तर और व्याख्या केवल आखिरी स्लाइड पर हैं।"
        ctas = "💬 अपना स्कोर कमेंट करें।\n📌 रिविज़न के लिए सेव करें।\n📤 अपने स्टडी पार्टनर्स के साथ शेयर करें।\n➕ ऐसे क्विज़ के लिए @Daily Gk को फॉलो करें।"
        tags = ["#DailyGK", "#HindiGK", "#GKQuiz", "#CompetitiveExams", "#UPSC", "#SSC", "#SamanyaGyan"]
    elif lang == "multi":
        hook = f"🧠 TEST YOUR KNOWLEDGE | మీ జ్ఞానాన్ని పరీక్షించుకోండి!"
        intro = f"{topic}పై మీ అవగాహనను ఈ quiz ద్వారా పరీక్షించుకోండి."
        swipe = "👉 Swipe through all slides. Answers & explanations are ONLY on the LAST SLIDE."
        ctas = "💬 Comment your score / మీ స్కోర్ కామెంట్ చేయండి.\n📌 Save for revision • 📤 Share with study partners\n➕ Follow @Daily Gk"
        tags = ["#DailyGK", "#GKQuiz", "#TeluguGK", "#CompetitiveExams", "#CurrentAffairs", "#StudyGram"]
    else:
        if "current" in kind:
            hook = f"📰 HOW WELL DO YOU KNOW {topic.upper()}?"
            intro = f"Catch up on {topic} and test your understanding with this quiz."
        elif "static" in kind:
            hook = f"🧠 CAN YOU MASTER THESE {topic.upper()} QUESTIONS?"
            intro = f"Strengthen your {topic} basics with this quick revision quiz."
        elif "reel" in kind:
            hook = f"⚡ QUICK GK CHALLENGE: CAN YOU GET THEM ALL RIGHT?"
            intro = f"Take a quick knowledge check on {topic}."
        else:
            hook = f"🧠 CAN YOU SCORE FULL MARKS?"
            intro = f"Test your knowledge of {topic} with this {content_type.lower()}."
        swipe = "👉 Swipe through all slides. Answers and explanations are ONLY on the LAST SLIDE."
        ctas = "💬 Comment your score.\n📌 Save this quiz for revision.\n📤 Share it with your study partners.\n➕ Follow @Daily Gk for more quizzes."
        tags = ["#DailyGK", "#GKQuiz", "#GeneralKnowledge", "#CompetitiveExams", "#UPSC", "#SSC", "#CurrentAffairs"]

    caption = f"{hook}\n\n{intro}\n{swipe}{exam_line}{part_line}\n\n{ctas}"
    custom_tags = quiz.get("hashtags") or []
    tags = list(dict.fromkeys([*custom_tags, *topic_tags, *tags]))[:8]
    caption += "\n\n" + " ".join(tags)
    if len(caption) > INSTAGRAM_CAPTION_LIMIT:
        raise ValueError(f"Generated caption is {len(caption)} characters; Instagram limit is {INSTAGRAM_CAPTION_LIMIT}.")
    return caption


def batches(items, quiz=None, size=7):
    return [items[i:i + size] for i in range(0, len(items), size)]



def render_slides(quiz):
    os.makedirs(OUT_DIR, exist_ok=True)
    qs = quiz["questions"]
    groups = batches(qs, quiz, 7)
    all_batches = []
    total_parts = len(groups)
    global_question_number = 1
    for part_index, group in enumerate(groups, 1):
        question_start = sum(len(g) for g in groups[:part_index - 1]) + 1
        mid = (len(group) + 1) // 2
        ans_groups = [g for g in (group[:mid], group[mid:]) if g]
        total_slides = 1 + len(group) + len(ans_groups)
        names = []
        cover_name = f"part{part_index:02d}_cover.jpg"
        cover_slide(quiz, part_index, total_parts, 1, total_slides).save(
            os.path.join(OUT_DIR, cover_name), "JPEG", quality=94, optimize=True)
        names.append(cover_name)
        for local_index, q in enumerate(group, 1):
            name = f"part{part_index:02d}_q{global_question_number:03d}.jpg"
            question_slide(q, global_question_number, len(qs), local_index + 1, total_slides, quiz.get("topic", "General Knowledge")).save(
                os.path.join(OUT_DIR, name), "JPEG", quality=94, optimize=True)
            names.append(name)
            global_question_number += 1
        for ans_idx, ans_group in enumerate(ans_groups, 1):
            answer_name = f"part{part_index:02d}_answers_{ans_idx}.jpg"
            ans_start = question_start if ans_idx == 1 else question_start + mid
            slide_num = 1 + len(group) + ans_idx
            answers_slide(
                ans_group, ans_start, part_index, total_parts,
                slide_num, total_slides, answer_part=ans_idx, total_answer_parts=len(ans_groups)
            ).save(os.path.join(OUT_DIR, answer_name), "JPEG", quality=94, optimize=True)
            names.append(answer_name)
        all_batches.append({"part": part_index, "question_start": question_start,
                            "question_end": question_start + len(group) - 1, "slides": names})
    return all_batches


def cmd_generate():
    manual = os.path.join(
        "quizzes",
        f"{TODAY}.json"
    )

    if not os.path.isfile(manual):
        sys.exit(
            f"ఈరోజు quiz JSON దొరకలేదు: {manual}\n"
            "మీరు ఇచ్చిన ప్రశ్నలతో ఈ తేదీ పేరుతో JSON upload చేయండి."
        )

    with open(manual, encoding="utf-8") as fh:
        quiz = validate_quiz(json.load(fh))

    quiz["batches"] = render_slides(quiz)
    quiz["date"] = TODAY

    with open(QUIZ_JSON, "w", encoding="utf-8") as fh:
        json.dump(
            quiz,
            fh,
            ensure_ascii=False,
            indent=2
        )

    print(
        f"Generated {len(quiz['questions'])} question(s) "
        f"in {len(quiz['batches'])} Instagram/Facebook batch(es)."
    )


def graph_post(path, token, **params):
    params["access_token"] = token

    response = requests.post(
        f"{GRAPH}/{path}",
        data=params,
        timeout=90
    )

    try:
        data = response.json()
    except ValueError:
        raise RuntimeError(
            f"Graph API returned non-JSON response "
            f"({response.status_code})."
        )

    if response.status_code >= 400 or "error" in data:
        raise RuntimeError(
            f"Graph API error on {path}: {data}"
        )

    return data


def graph_get(path, token, **params):
    params["access_token"] = token

    response = requests.get(
        f"{GRAPH}/{path}",
        params=params,
        timeout=60
    )

    try:
        data = response.json()
    except ValueError:
        raise RuntimeError(f"Graph API returned non-JSON response ({response.status_code}).")

    if response.status_code >= 400 or "error" in data:
        raise RuntimeError(
            f"Graph API error on {path}: {data}"
        )

    return data


def wait_ready(container_id, token, tries=20, wait=6):
    for _ in range(tries):
        status = graph_get(
            container_id,
            token,
            fields="status_code"
        ).get("status_code")

        if status == "FINISHED":
            return

        if status in ("ERROR", "EXPIRED"):
            raise RuntimeError(
                f"Instagram container {container_id} status: {status}"
            )

        time.sleep(wait)

    raise TimeoutError(
        f"Instagram container {container_id} not ready in time."
    )


def public_urls(batch):
    repo = os.environ["GITHUB_REPOSITORY"]
    branch = os.getenv("GITHUB_REF_NAME", "main")

    base = (
        f"https://raw.githubusercontent.com/"
        f"{repo}/{branch}/public_images/{TODAY}"
    )

    return [
        f"{base}/{name}"
        for name in batch["slides"]
    ]


def post_instagram_batch(quiz, batch, total_parts, token):
    ig = os.environ["IG_USER_ID"]

    urls = public_urls(batch)

    if not 2 <= len(urls) <= 10:
        raise ValueError(
            f"Carousel must contain 2–10 slides; got {len(urls)}."
        )

    # Prepare the complete caption before creating/publishing media.
    caption = build_caption(
        quiz,
        batch,
        total_parts
    )

    children = []

    for url in urls:
        result = graph_post(
            f"{ig}/media",
            token,
            image_url=url,
            is_carousel_item="true"
        )

        children.append(result["id"])

    for child_id in children:
        wait_ready(child_id, token)

    carousel = graph_post(
        f"{ig}/media",
        token,
        media_type="CAROUSEL",
        children=",".join(children),
        caption=caption
    )

    wait_ready(carousel["id"], token)

    published = graph_post(
        f"{ig}/media_publish",
        token,
        creation_id=carousel["id"]
    )

    media_id = published["id"]

    print(
        f"Instagram Part {batch['part']} published: {media_id}"
    )



def cmd_post():
    def cmd_post():
    skip_dates = {
        d.strip() for d in os.getenv("SKIP_POST_DATES", "").split(",") if d.strip()
    }
    if TODAY in skip_dates:
        print(f"Skipping post for {TODAY} (configured in SKIP_POST_DATES).")
        return

    if not os.path.isfile(QUIZ_JSON):
        ...
    if not os.path.isfile(QUIZ_JSON):
        sys.exit(
            f"Generated quiz file not found: {QUIZ_JSON}. "
            "Run generate first."
        )

    with open(QUIZ_JSON, encoding="utf-8") as fh:
        quiz = validate_quiz(json.load(fh))

    token = os.environ.get("FB_PAGE_TOKEN")

    if not token:
        sys.exit(
            "FB_PAGE_TOKEN Secret is required as the Graph API Page token "
            "for Instagram and Facebook publishing."
        )

    # Recalculate batches to ensure captions fit the limit.
    groups = batches(quiz["questions"], quiz, 7)

    all_batches = []
    question_start = 1

    for part_index, group in enumerate(groups, 1):
        question_end = question_start + len(group) - 1

        all_batches.append({
            "part": part_index,
            "question_start": question_start,
            "question_end": question_end,
            "slides": [f"part{part_index:02d}_cover.jpg"] +
                      [f"part{part_index:02d}_q{i:03d}.jpg" for i in range(question_start, question_end + 1)] +
                      ([f"part{part_index:02d}_answers_1.jpg"] if len(group) <= 1 else
                       [f"part{part_index:02d}_answers_1.jpg", f"part{part_index:02d}_answers_2.jpg"])
        })

        question_start = question_end + 1

    # Confirm all generated slide files exist before posting.
    for batch in all_batches:
        for name in batch["slides"]:
            path = os.path.join(OUT_DIR, name)

            if not os.path.isfile(path):
                sys.exit(
                    f"Slide file missing: {path}. "
                    "Run generate first."
                )

    total_parts = len(all_batches)

    delay_seconds = int(os.getenv("POST_BATCH_DELAY_SECONDS", "300"))
    for idx, batch in enumerate(all_batches):
        if idx > 0 and delay_seconds > 0:
            print(
                f"Waiting {delay_seconds}s before publishing "
                f"Part {batch['part']}/{total_parts}..."
            )
            time.sleep(delay_seconds)

        post_instagram_batch(
            quiz,
            batch,
            total_parts,
            token
        )

        post_facebook_batch(
            quiz,
            batch,
            total_parts,
            token
        )



def post_facebook_batch(quiz, batch, total_parts, token):
    """Publish one Facebook Page multi-photo post for this quiz batch."""
    page_id = os.environ.get("FB_PAGE_ID")
    if not page_id:
        raise RuntimeError(
            "FB_PAGE_ID Secret is required for Facebook Page publishing."
        )

    urls = public_urls(batch)
    if not 2 <= len(urls) <= 10:
        raise ValueError(
            f"Facebook multi-photo post must contain 2–10 photos; got {len(urls)}."
        )

    # Same answer-free caption for Instagram and Facebook.
    caption = build_caption(quiz, batch, total_parts)

    # Upload each image as an unpublished Page photo, then attach all
    # returned photo IDs to one Page feed post.
    photo_ids = []
    for url in urls:
        photo = graph_post(
            f"{page_id}/photos",
            token,
            url=url,
            published="false"
        )
        photo_id = photo.get("id")
        if not photo_id:
            raise RuntimeError(
                f"Facebook did not return a photo ID for {url}: {photo}"
            )
        photo_ids.append(photo_id)

    feed_params = {"message": caption}
    for index, photo_id in enumerate(photo_ids):
        feed_params[f"attached_media[{index}]"] = json.dumps(
            {"media_fbid": photo_id}
        )

    published = graph_post(
        f"{page_id}/feed",
        token,
        **feed_params
    )
    post_id = published.get("id")
    if not post_id:
        raise RuntimeError(
            f"Facebook did not return a post ID: {published}"
        )

    print(
        f"Facebook Page Part {batch['part']} published as one "
        f"multi-photo post: {post_id}"
    )


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "all"

    if action in ("generate", "all"):
        cmd_generate()

    if action in ("post", "all"):
        cmd_post()

    if action not in ("generate", "post", "all"):
        sys.exit(
            "Invalid command. Use: generate, post, or all."
        )
