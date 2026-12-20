# Three Years in One

Situational Awareness LP told its investors in November 2026 that 2027 will bring three years of AI progress in one, and that markets are pricing the opposite. This site tracks the letter's checkable predictions against public data and says which side the evidence favours.

This repository is the database. The site is one static page that reads two files.

| File | What it holds | Who changes it |
|---|---|---|
| `data/predictions.json` | The 17 tracked predictions: claim, the letter's number, the market's number, verdict, linked articles | A person, or an agent through a pull request |
| `data/series.json` | Fetched numbers: Epoch Capabilities Index, US real yields, share prices, Polymarket odds, GPU rental prices (price lists, and rentable-now prices from the United Compute GPU Price Index, CC BY 4.0) | `pipeline/fetch.py`, daily |
| `pipeline/fetch.py` | The fetch script. Python standard library only, no API keys | |
| `index.html` | The page | |

## Run it

```
python3 pipeline/fetch.py        # refresh data/series.json
python3 -m http.server 8000      # then open http://localhost:8000
```

## Rules

- Numbers come only from public sources, each named next to its chart.
- A verdict changes only through a commit to `data/predictions.json`, so every change has a date and a diff.
- Verdict texts quote fetched numbers as placeholders such as `{ant_move}`. The page fills them from `facts` in `data/series.json`, so the wording changes only through a commit while its numbers follow the daily data.
- The letter is cited by page number. It is not hosted here.
- Verdicts are one reader's judgement. Nothing here is investment advice.

Not affiliated with Situational Awareness LP.
