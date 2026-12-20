#!/usr/bin/env python3
"""Fetch every numeric series the site shows. Standard library only, no API keys.

Writes data/series.json. Each source is independent: if one fails, its key holds
{"error": "..."} and the others are still written.
"""
import csv, io, json, os, re, sys, urllib.parse, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

UA = "Mozilla/5.0 (three-years-in-one data fetch)"
LETTER_DATE = "2026-11-24"
OUT = Path(__file__).resolve().parent.parent / "data" / "series.json"


def get(url, timeout=40):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


# ---------- Epoch Capabilities Index: pace of frontier progress ----------
def eci():
    rows = list(csv.DictReader(io.StringIO(get("https://epoch.ai/data/eci_scores.csv"))))
    pts = []
    for r in rows:
        try:
            pts.append((r["date"][:10], float(r["eci"]), r["Display name"] or r["Model"]))
        except (ValueError, KeyError):
            continue
    pts.sort()
    frontier, best = [], -1e9
    for d, v, name in pts:
        if v > best:
            best = v
            frontier.append({"date": d, "eci": round(v, 2), "model": name})

    def at(day):
        v = None
        for p in frontier:
            if p["date"] <= day:
                v = p["eci"]
        return v

    today = date.today().isoformat()
    year_ago = (date.today() - timedelta(days=365)).isoformat()
    base = (at("2025-12-31") - at("2023-12-31")) / 2.0          # points per year, 2024-25
    trailing = at(today) - at(year_ago)                           # points, last 12 months
    days_2026 = (date.today() - date(2025, 12, 31)).days
    ytd_annualised = (at(today) - at("2025-12-31")) / days_2026 * 365
    return {
        "source": "Epoch AI, Epoch Capabilities Index (CC BY 4.0)",
        "source_url": "https://epoch.ai/data",
        "frontier": [p for p in frontier if p["date"] >= "2023-01-01"],
        "baseline_points_per_year_2024_25": round(base, 2),
        "trailing_12m_points": round(trailing, 2),
        "ytd_2026_annualised_points": round(ytd_annualised, 2),
        "multiplier_trailing_12m": round(trailing / base, 2),
        "multiplier_2026_ytd": round(ytd_annualised / base, 2),
        "frontier_at_letter": at(LETTER_DATE),
        "frontier_end_2026_needed_note": "2027 multiplier = points gained in 2027 / baseline points per year",
    }


# ---------- US Treasury real yields (TIPS) ----------
def real_yields():
    out = []
    for year in (2025, 2026):
        xml = get("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml"
                  f"?data=daily_treasury_real_yield_curve&field_tdr_date_value={year}")
        for entry in xml.split("<entry>")[1:]:
            d = re.search(r"NEW_DATE[^>]*>(\d{4}-\d{2}-\d{2})", entry)
            y10 = re.search(r"TC_10YEAR[^>]*>([-\d.]+)", entry)
            y30 = re.search(r"TC_30YEAR[^>]*>([-\d.]+)", entry)
            if d and y10 and y30:
                out.append({"date": d.group(1), "y10": float(y10.group(1)), "y30": float(y30.group(1))})
    out.sort(key=lambda r: r["date"])
    at_letter = [r for r in out if r["date"] <= LETTER_DATE][-1]
    weekly = out[::5] + ([out[-1]] if out[-1] not in out[::5] else [])
    return {"source": "US Treasury, daily par real yield curve",
            "source_url": "https://home.treasury.gov/resource-center/data-chart-center/interest-rates",
            "series": weekly, "at_letter": at_letter, "latest": out[-1]}


# ---------- Share prices (Yahoo Finance chart endpoint) ----------
TICKERS = {
    # named in the letter as held
    "ANT": ("Anthropic", "held"), "000660.KS": ("SK Hynix", "held"), "285A.T": ("Kioxia", "held"),
    "BE": ("Bloom Energy", "held"), "SHAZ": ("Sharon AI", "held"),
    # named as cheap / bullish, holding not stated
    "005930.KS": ("Samsung Electronics", "bullish"), "CRWV": ("CoreWeave", "bullish"),
    "NBIS": ("Nebius", "bullish"), "IREN": ("IREN", "bullish"),
    # named as long-run losers under superintelligence
    "NVDA": ("Nvidia", "bearish_long_run"), "MSFT": ("Microsoft", "bearish_long_run"),
    "AAPL": ("Apple", "bearish_long_run"), "ASML": ("ASML", "bearish_long_run"),
    "LLY": ("Eli Lilly", "bearish_long_run"),
    # benchmarks the letter compares itself with, plus broad market and software
    "SMH": ("Semiconductor ETF (SMH)", "benchmark"), "SPY": ("S&P 500 ETF (SPY)", "benchmark"),
    "IGV": ("Software ETF (IGV)", "benchmark"),
}


def prices():
    start = int(datetime(2026, 11, 2, tzinfo=timezone.utc).timestamp())
    end = int(datetime.now(timezone.utc).timestamp())
    out = {}
    for sym, (name, group) in TICKERS.items():
        try:
            j = json.loads(get("https://query1.finance.yahoo.com/v8/finance/chart/"
                               f"{urllib.parse.quote(sym)}?period1={start}&period2={end}&interval=1d"))
            res = j["chart"]["result"][0]
            closes = res["indicators"]["quote"][0]["close"]
            ser = [{"date": datetime.fromtimestamp(t, timezone.utc).date().isoformat(), "close": round(c, 4)}
                   for t, c in zip(res["timestamp"], closes) if c is not None]
            base = [p for p in ser if p["date"] <= LETTER_DATE][-1]
            out[sym] = {"name": name, "group": group, "currency": res["meta"].get("currency"),
                        "base_date": base["date"], "base_close": base["close"],
                        "latest_date": ser[-1]["date"], "latest_close": ser[-1]["close"],
                        "return_since_letter": round(ser[-1]["close"] / base["close"] - 1, 4),
                        "series": [{"date": p["date"], "idx": round(p["close"] / base["close"] * 100, 2)}
                                   for p in ser if p["date"] >= base["date"]]}
        except Exception as e:  # noqa: BLE001
            out[sym] = {"name": name, "group": group, "error": f"{type(e).__name__}: {e}"}
    return {"source": "Yahoo Finance daily closes, local currency, not total return",
            "letter_date": LETTER_DATE, "tickers": out}


# ---------- Polymarket: what the market expects ----------
def implied_median(markets):
    """markets: list of (threshold, P(above)). Linear interpolation at P = 0.5."""
    ms = sorted(markets)
    for (x0, p0), (x1, p1) in zip(ms, ms[1:]):
        if p0 >= 0.5 >= p1 and p0 != p1:
            return round(x0 + (p0 - 0.5) / (p0 - p1) * (x1 - x0), 2)
    return None


def polymarket_event(slug):
    ev = json.loads(get(f"https://gamma-api.polymarket.com/events?slug={slug}"))[0]
    ladder = []
    for m in ev.get("markets", []):
        label = m.get("groupItemTitle") or ""
        num = re.search(r"([\d.]+)", label.replace(",", ""))
        try:
            p_yes = float(json.loads(m["outcomePrices"])[0])
        except Exception:  # noqa: BLE001
            continue
        if num:
            ladder.append((float(num.group(1)), p_yes))
    ladder.sort()
    return {"title": ev.get("title"), "url": f"https://polymarket.com/event/{slug}",
            "end": (ev.get("endDate") or "")[:10], "volume_usd": round(float(ev.get("volume") or 0)),
            "ladder": [{"above": x, "p": p} for x, p in ladder], "implied_median": implied_median(ladder)}


def polymarket():
    out = {}
    slugs = {
        "ant_fy2027_revenue_busd": "will-anthropic-ant-2027-revenue-be-above",
        "ant_q1_2027_revenue_busd": "will-anthropic-ant-q1-revenue-be-above",
    }
    for key, slug in slugs.items():
        try:
            out[key] = polymarket_event(slug)
        except Exception as e:  # noqa: BLE001
            out[key] = {"error": f"{type(e).__name__}: {e}"}
    curve = []
    for month, slug_m in [("2026-12", "december-2026"), ("2027-01", "january-2027"), ("2027-02", "february-2027"),
                          ("2027-03", "march-2027"), ("2027-09", "september-2027")]:
        try:
            ev = polymarket_event(f"h100-average-rental-price-in-{slug_m}")
            curve.append({"month": month, "implied_median_usd_per_hour": ev["implied_median"],
                          "ladder": ev["ladder"], "url": ev["url"], "volume_usd": ev["volume_usd"]})
        except Exception as e:  # noqa: BLE001
            curve.append({"month": month, "error": f"{type(e).__name__}: {e}"})
    out["h100_rental_curve"] = curve
    out["source"] = "Polymarket (gamma API). Implied median = threshold where P(above) crosses 50%, interpolated."
    return out


# ---------- Open GPU rental index ----------
def gpu_index():
    j = json.loads(get("https://raw.githubusercontent.com/ewyluda/gpu-price-index/main/site/data/history.json"))
    h = j["series"]["H100"]
    rows = [{"date": d, "index": h["index"][i], "spot": h["spot"][i]} for i, d in enumerate(j["dates"])]
    rows = [r for r in rows if r["index"] is not None]
    at_letter = [r for r in rows if r["date"] <= LETTER_DATE]
    return {"source": "ewyluda/gpu-price-index, H100 index in USD per GPU-hour (daily, public price lists)",
            "source_url": "https://github.com/ewyluda/gpu-price-index",
            "h100": rows, "at_letter": at_letter[-1] if at_letter else None, "latest": rows[-1]}


# ---------- United Compute: what a GPU can be rented for right now ----------
UC_INDEXES = {"h100": "H100", "h200": "H200", "b200": "B200"}


def uc_index():
    """Median across clouds of each cloud's cheapest rentable on-demand price for one GPU.

    The daily value jumps as clouds sell out and restock, so the site plots avg7: the mean
    of the daily closes over the trailing seven days. Earlier days are kept from the last
    run in case the source shortens its history.
    """
    j = json.loads(get("https://unitedcompute.ai/api/v1/index?history=daily"))
    old = (json.loads(OUT.read_text()).get("uc_index") or {}).get("indexes", {}) if OUT.exists() else {}
    out = {}
    for ix in j["indexes"]:
        if ix["index"] not in UC_INDEXES:
            continue
        by_date = {r["date"]: r for r in (old.get(ix["index"]) or {}).get("daily", [])}
        for r in ix.get("daily") or []:
            by_date[r["date"]] = {"date": r["date"], "close": r["close"], "clouds": r.get("clouds")}
        rows = [by_date[d] for d in sorted(by_date)]
        for r in rows:
            since = (date.fromisoformat(r["date"]) - timedelta(days=6)).isoformat()
            window = [x["close"] for x in rows if since <= x["date"] <= r["date"]]
            r["avg7"] = round(sum(window) / len(window), 3)
        at_letter = [r for r in rows if r["date"] <= LETTER_DATE]
        base = at_letter[-1] if at_letter else None
        out[ix["index"]] = {
            "name": UC_INDEXES[ix["index"]], "daily": rows, "at_letter": base, "latest": rows[-1],
            "change_since_letter": round(rows[-1]["avg7"] / base["avg7"] - 1, 4) if base else None,
            "clouds_rentable": ix.get("clouds"),
            "clouds_sold_out": sum(1 for x in ix.get("excluded") or [] if x.get("reason") == "Sold out"),
        }
    if "h100" not in out:
        raise RuntimeError("no H100 index in the response")
    return {"source": "United Compute GPU Price Index (CC BY 4.0): median across clouds of the cheapest "
                      "rentable on-demand price for one GPU, USD per GPU-hour",
            "source_url": "https://unitedcompute.ai/gpu-price-index", "indexes": out}


# ---------- Hyperscaler capital expenditure (SEC EDGAR XBRL) ----------
CAPEX = {  # company: (CIK, XBRL concept for purchases of property and equipment)
    "Microsoft": ("0000789019", "PaymentsToAcquirePropertyPlantAndEquipment"),
    "Alphabet": ("0001652044", "PaymentsToAcquirePropertyPlantAndEquipment"),
    "Amazon": ("0001018724", "PaymentsToAcquireProductiveAssets"),
    "Meta": ("0001326801", "PaymentsToAcquirePropertyPlantAndEquipment"),
}
SEC_UA = os.environ.get("SEC_USER_AGENT")  # the SEC rejects requests without a contact email; set it outside the repo


def capex():
    """Filings report cash flow year-to-date, so single quarters come from differencing."""
    if not SEC_UA:
        raise RuntimeError("SEC_USER_AGENT is not set; capex feed skipped")
    by_company = {}
    for name, (cik, concept) in CAPEX.items():
        req = urllib.request.Request(f"https://data.sec.gov/api/xbrl/companyconcept/CIK{cik}/us-gaap/{concept}.json",
                                     headers={"User-Agent": SEC_UA})
        with urllib.request.urlopen(req, timeout=40) as r:
            facts = json.loads(r.read())["units"]["USD"]
        spans = {}                                   # (start, end) -> value, latest filing wins
        for f in sorted(facts, key=lambda f: f["filed"]):
            if "start" in f:
                spans[(f["start"], f["end"])] = f["val"]
        quarters = {}
        for start in sorted({s for s, _ in spans}):
            prev_val = 0
            for (s, end), val in sorted((k, v) for k, v in spans.items() if k[0] == start):
                days = (date.fromisoformat(end) - date.fromisoformat(s)).days
                if days > 380:
                    continue
                quarters[end] = val - prev_val   # the part of the year since the previous period end
                prev_val = val
        by_company[name] = {e: v for e, v in quarters.items() if e >= "2023-01-01"}
    ends = sorted(set.intersection(*[set(q) for q in by_company.values()]))
    series = [{"quarter_end": e, "total_busd": round(sum(q[e] for q in by_company.values()) / 1e9, 1),
               **{n: round(q[e] / 1e9, 1) for n, q in by_company.items()}} for e in ends]
    latest = series[-1]
    year_ago = next((r for r in series if r["quarter_end"][:4] == str(int(latest["quarter_end"][:4]) - 1)
                     and r["quarter_end"][5:] == latest["quarter_end"][5:]), None)
    return {"source": "SEC EDGAR XBRL: cash paid for property and equipment, Microsoft, Alphabet, Amazon, Meta",
            "source_url": "https://www.sec.gov/edgar", "series": series, "latest": latest,
            "yoy_growth": round(latest["total_busd"] / year_ago["total_busd"] - 1, 3) if year_ago else None}


# ---------- Facts: the numbers that verdict texts quote ----------
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


def _move(x):
    r = round(x * 100)
    return "flat" if r == 0 else f"{'up' if r > 0 else 'down'} {abs(r)}%"


def _day(iso):
    d = date.fromisoformat(iso[:10])
    return f"{d.day} {MONTHS[d.month - 1]}" + ("" if d.year == date.today().year else f" {d.year}")


def facts(r):
    """Short formatted values, keyed by name. A verdict in data/predictions.json quotes one as {name}
    and the page fills it in, so the numbers in verdict texts are never older than the data."""
    t = r["prices"]["tickers"]
    pm, uc = r["polymarket"], r["uc_index"]["indexes"]
    curve = [c for c in pm["h100_rental_curve"] if c.get("implied_median_usd_per_hour")]
    month = lambda m: f"{MONTHS[int(m[5:7]) - 1]} {m[:4]}"
    top = max(r["eci"]["frontier"], key=lambda f: f["eci"])
    q = r["capex"]["latest"]["quarter_end"]
    yoy = r["capex"]["yoy_growth"]
    g = r["gpu_index"]
    makers = {
        "eci_2026_pace": lambda: f"{r['eci']['multiplier_2026_ytd']:.1f}x",
        "eci_top_model": lambda: top["model"],
        "eci_top_date": lambda: _day(top["date"]),
        "ant_move": lambda: _move(t["ANT"]["return_since_letter"]),
        "ant_price": lambda: f"{t['ANT']['latest_close']:.2f}",
        "ant_date": lambda: _day(t["ANT"]["latest_date"]),
        "ant_2027_median": lambda: f"${pm['ant_fy2027_revenue_busd']['implied_median']:.0f}B",
        "ant_2027_p180": lambda: f"{next(l['p'] for l in pm['ant_fy2027_revenue_busd']['ladder'] if l['above'] == 180):.0%}",
        "ant_q1_median": lambda: f"${pm['ant_q1_2027_revenue_busd']['implied_median']:.0f}B",
        "ant_q1_annualised": lambda: f"${pm['ant_q1_2027_revenue_busd']['implied_median'] * 4:.0f}B",
        "h100_list_move": lambda: _move(g["latest"]["index"] / g["at_letter"]["index"] - 1),
        "h100_rent_move": lambda: _move(uc["h100"]["change_since_letter"]),
        "h200_rent_move": lambda: _move(uc["h200"]["change_since_letter"]),
        "b200_rent_move": lambda: _move(uc["b200"]["change_since_letter"]),
        "h100_pm_first": lambda: f"${curve[0]['implied_median_usd_per_hour']:.2f}",
        "h100_pm_first_month": lambda: month(curve[0]["month"]),
        "h100_pm_last": lambda: f"${curve[-1]['implied_median_usd_per_hour']:.2f}",
        "h100_pm_last_month": lambda: month(curve[-1]["month"]),
        "kioxia_move": lambda: _move(t["285A.T"]["return_since_letter"]),
        "hynix_move": lambda: _move(t["000660.KS"]["return_since_letter"]),
        "samsung_move": lambda: _move(t["005930.KS"]["return_since_letter"]),
        "nvda_move": lambda: _move(t["NVDA"]["return_since_letter"]),
        "capex_latest": lambda: f"${r['capex']['latest']['total_busd']}B",
        "capex_quarter": lambda: f"{['first', 'second', 'third', 'fourth'][(int(q[5:7]) - 1) // 3]} quarter of {q[:4]}",
        "capex_yoy": lambda: f"{abs(yoy):.0%} {'more' if yoy >= 0 else 'less'} than",
        "real_10y": lambda: f"{r['real_yields']['latest']['y10']:.2f}%",
        "real_10y_at_letter": lambda: f"{r['real_yields']['at_letter']['y10']:.2f}%",
    }
    out = {}
    for name, make in makers.items():
        try:
            out[name] = make()
        except Exception:  # noqa: BLE001  one missing input must not blank the others
            out[name] = "n/a"
    return out


def main():
    result = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "letter_date": LETTER_DATE}
    previous = json.loads(OUT.read_text()) if OUT.exists() else {}
    for name, fn in [("eci", eci), ("real_yields", real_yields), ("prices", prices),
                     ("polymarket", polymarket), ("gpu_index", gpu_index), ("uc_index", uc_index), ("capex", capex)]:
        try:
            result[name] = fn()
            print(f"ok    {name}", file=sys.stderr)
        except Exception as e:  # noqa: BLE001
            # keep the last good copy so one failing source never blanks a chart
            old = previous.get(name)
            if isinstance(old, dict) and "error" not in old:
                result[name] = {**old, "stale_since": old.get("stale_since") or previous.get("generated_at")}
            else:
                result[name] = {"error": f"{type(e).__name__}: {e}"}
            print(f"FAIL  {name}: {e}", file=sys.stderr)
    try:
        result["facts"] = facts(result)
    except Exception as e:  # noqa: BLE001
        result["facts"] = previous.get("facts", {})
        print(f"FAIL  facts: {e}", file=sys.stderr)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=1))
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)", file=sys.stderr)


if __name__ == "__main__":
    main()
