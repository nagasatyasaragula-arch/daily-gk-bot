# Daily GK automation starter

Generates a 12 PM current-affairs poster and a 3 PM quiz carousel from two separate manually supplied source files. English output; Telugu or English source input is accepted.

## Setup
1. Upload the contents of this folder to the root of your private `daily-gk-bot` GitHub repository.
2. Add repository secret `GEMINI_API_KEY`.
3. Optionally add repository variable `GEMINI_MODEL` (default: `gemini-3.5-flash-lite`).
4. Put the 12 PM material in `sources/news.txt` and the independent 3 PM quiz material in `sources/quiz_source.txt`.
5. Run the `Daily GK News` or `Daily GK Quiz` workflow manually from GitHub Actions to test. Scheduled runs are 12 PM and 3 PM IST respectively.

## Outputs
- News: `output/news_poster.png`, `output/news.json`, `output/news_caption.txt`
- Quiz: `output/quiz_01.png` through `output/quiz_10.png`, `output/quiz_11_answer_key.png`, `output/quiz.json`, `output/quiz_caption.txt`
- Wikimedia image attribution metadata is saved in JSON alongside generated content.

## Important
The 12 PM News workflow generates a poster and attempts to publish it to the Facebook Page and Instagram Professional account. The 3 PM Quiz workflow currently only generates files and uploads them as a workflow artifact; quiz auto-publishing is not connected yet. Wikimedia Commons images have individual licenses; check the saved attribution/license details before reuse. Scheduled GitHub Actions may start later than the exact scheduled time.

## Quiz post batching

The 3 PM quiz generator creates question-post folders with **up to 9 question
slides per post**. If there are more than 9 questions, it creates additional
question posts in order. A separate answer-key post is generated after all
question posts, so the answer key is always last.

The exact order and filenames are recorded in `output/quiz_posts/manifest.json`.
Each post folder contains its slide images and `caption.txt`.

Quiz publishing is not connected yet; the quiz workflow uploads generated files as a GitHub Actions artifact.


## News publishing setup (Facebook + Instagram)

The News workflow now runs `publish_news.py` after poster generation. It uploads
the PNG to Cloudinary (public HTTPS URL required by Instagram), then publishes
the image to the Facebook Page and Instagram Professional account.

Add these repository Actions secrets before running the workflow:
- `META_ACCESS_TOKEN` — Facebook Page Access Token
- `FB_PAGE_ID` — Daily GK Facebook Page ID
- `IG_USER_ID` — Instagram Professional Account ID linked to the Page
- `CLOUDINARY_CLOUD_NAME` — Cloudinary cloud name
- `CLOUDINARY_UPLOAD_PRESET` — an unsigned image-upload preset name

Create a Cloudinary account, create an **unsigned** upload preset restricted to
images if possible, and add the two Cloudinary values as GitHub repository
secrets. Never put tokens or API secrets in source files.

Publishing is a real external action. The workflow checks that all five
publishing secrets are present before creating a public post. Test manually
with reviewed content first, then verify both the Facebook Page and Instagram
account. If the workflow reports a failure after Facebook succeeds, check the
Facebook Page before rerunning: a rerun can create a duplicate Facebook post.
The generated files are uploaded as a workflow artifact even if publishing fails.

The Page access token can require renewed authorization when its data-access
window expires, even if the debugger displays a long-lived or non-expiring token.
Never paste access tokens into source files, issues, logs, or chat.


## 12 PM News poster design
The news poster follows the Daily GK editorial newsroom master template: 1080x1350 (3:4), topic-specific palette, top subject/exam pill, large headline, one-line summary, unboxed visual flow, complete key-points card, bottom exam capsule, and exact footer `Daily Gk @ dailygkon`. A Wikimedia Commons topic photo is embedded when a usable image is found; attribution metadata is saved in `output/news.json`. No middle frosted summary banner or duplicate headline box is used.
