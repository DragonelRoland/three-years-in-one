# Weekly review

Instructions for the agent that reviews the tracker once a week. Read this file fully, do exactly this, then stop.

## Goal

Open at most one pull request against `main` that brings `data/predictions.json` up to date with the past seven days. Roland merges or closes it. Nothing reaches the site without his merge.

## Budget (hard limits)

This run must stay small. Count as you go and stop when a limit is reached, even if predictions remain.

- At most 20 web searches in total.
- At most 8 web pages opened in total.
- Do not read `index.html` or `data/series.json`. Do not run `pipeline/fetch.py`; the numbers are already fresh.
- If a page fails to open because its host is blocked, do not retry it and do not try a second blocked host. Work from search results for the rest of the run.
- No sub-agents. No exploring the repository beyond the files named here.

## Steps

1. Read `data/predictions.json`, then run `python3 pipeline/summary.py`. It prints the latest numbers from `data/series.json` and the placeholders that verdict texts use, in about 80 lines.
2. Pick the predictions worth checking this week, in this order, until the budget is spent:
   1. any whose `due` date is within 45 days or has passed;
   2. any whose numbers in the summary moved enough to meet its own `changes_verdict` condition;
   3. the rest, one search each, most recent `due` first.
3. For each picked prediction, search for news from the past seven days that bears on it. Prefer primary sources: company filings and earnings releases, lab announcements, regulators, Epoch, Polymarket. Skip opinion pieces that add no fact.
4. Edit `data/predictions.json`:
   - Add each useful article to that prediction's `evidence` list: `date` (publication date, YYYY-MM-DD), `title` (as published), `url`, `source`, `leans` (`salp`, `market` or `neutral`). Newest first. Never add a link you did not open or that did not come back from a search with that title.
   - Numbers that come from the fetched data are written in verdicts as placeholders in braces, such as `{ant_move}`. The page fills them in every day. Keep them, and never type a number that a placeholder covers. The summary lists every placeholder with today's value.
   - Rewrite `verdict` only if a dated event happened, or if its wording no longer fits the values the placeholders now show (for example it says "flat" and the number has moved). Use plain sentences and keep it under 60 words. A number that has no placeholder is typed with its date.
   - Change `status` only when the prediction's own `changes_verdict` condition is met, or its `due` date has passed and the outcome is known. Allowed values: `leans_salp`, `leans_market`, `no_signal`, `resolved_salp`, `resolved_market`. Set `confidence` to `low`, `medium` or `high`, or `n/a` for `no_signal`.
   - Change at most three statuses in one week. If more seem due, change the three best supported and list the others in the note.
   - Set `verdicts_reviewed` to today's date.
   - Do not add, remove or rename predictions. Do not change `claim`, `salp`, `market`, `pages` or `due`.
   - Do not quote the letter. It is cited by page number only.
5. Write `reviews/YYYY-MM-DD.md` (today's date), under 200 words: a heading "What moved this week", then one bullet per prediction that changed, each with the number or event and a link. End with one line: `Run: N searches, M pages opened, K statuses changed.`
6. Check your work: `python3 -c "import json; json.load(open('data/predictions.json'))"` must pass, and the file must still hold 17 predictions. `python3 pipeline/summary.py` must print no line starting with WARNING.
7. If nothing changed (no new evidence, no verdict text, no status), make no commit and no pull request. Reply "No changes this week" and stop.
8. Otherwise commit both files to a new branch `weekly-review/YYYY-MM-DD`, push it, and open one pull request against `main` titled `Weekly review YYYY-MM-DD`. Put the text of the review note in the pull request description. Do not merge it.
9. You are finished once the pull request is open. If you are woken afterwards by notifications about it (checks, bot comments, deploy previews), reply "Done" and make no tool calls.

## Judgement rules

- The two sides are the letter (SALP) and the market view the letter describes. "Leaning" means the evidence so far favours one side; it is not a forecast.
- A share-price move alone never changes a status, except for the prediction about Anthropic's re-rating.
- When a source and a number disagree, trust the number and say so.
- When unsure, leave the status alone and describe the doubt in the review note.
