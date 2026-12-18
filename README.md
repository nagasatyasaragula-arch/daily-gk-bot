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
This starter only generates poster files and workflow artifacts. It does **not** publish to Facebook or Instagram yet. Meta publishing, public image hosting, and token-expiry handling must be added and tested separately. Wikimedia Commons images have individual licenses; check the saved attribution/license details before reuse. Scheduled GitHub Actions may start later than the exact scheduled time.
