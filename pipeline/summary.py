"""Print the latest numbers from data/series.json in a few lines.

The weekly review reads this instead of the full file, which is mostly
chart history.
"""
import json
import re
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def pct(x):
    return "n/a" if x is None else f"{x * 100:+.1f}%"


def main():
    s = json.loads((ROOT / "data" / "series.json").read_text(encoding="utf-8"))
    print(f"generated_at: {s.get('generated_at')}   letter_date: {s.get('letter_date')}")
    for key in ("eci", "real_yields", "prices", "polymarket", "gpu_index", "uc_index", "capex"):
        stale = (s.get(key) or {}).get("stale_since")
        if stale:
            print(f"WARNING: {key} is stale since {stale}")

    e = s.get("eci") or {}
    if e:
        top = max(e["frontier"], key=lambda r: r["eci"])
        print("\nEpoch Capabilities Index")
        print(f"  frontier: {top['model']} {top['eci']} ({top['date']})")
        print(f"  pace vs 2024-25: trailing 12 months {e.get('multiplier_trailing_12m')}x, "
              f"2026 year to date {e.get('multiplier_2026_ytd')}x")

    r = s.get("real_yields") or {}
    if r:
        print("\nUS real yields (10y / 30y)")
        for label in ("at_letter", "latest"):
            v = r.get(label) or {}
            print(f"  {label}: {v.get('date')}  {v.get('y10')} / {v.get('y30')}")

    p = (s.get("prices") or {}).get("tickers") or {}
    if p:
        print("\nPrices since the letter (symbol, name, group, base close, latest close, return)")
        for sym, t in p.items():
            print(f"  {sym}  {t.get('name')}  {t.get('group')}  "
                  f"{t.get('base_close')} ({t.get('base_date')}) -> "
                  f"{t.get('latest_close')} ({t.get('latest_date')})  {pct(t.get('return_since_letter'))}")

    m = s.get("polymarket") or {}
    if m:
        print("\nPolymarket")
        for key, v in m.items():
            if key == "source":
                continue
            if isinstance(v, dict) and "ladder" in v:
                ladder = ", ".join(f">{x['above']:g}: {x['p']:.0%}" for x in v["ladder"])
                print(f"  {key}: implied median {v.get('implied_median')}  [{ladder}]")
            elif isinstance(v, list):
                curve = ", ".join(f"{x.get('month')}: {x.get('implied_median_usd_per_hour')}" for x in v)
                print(f"  {key} (implied median by month): {curve}")
            else:
                print(f"  {key}: {json.dumps(v)[:300]}")

    g = s.get("gpu_index") or {}
    if g:
        print("\nH100 rental, USD per GPU-hour")
        for label in ("at_letter", "latest"):
            print(f"  {label}: {json.dumps(g.get(label))}")

    u = (s.get("uc_index") or {}).get("indexes") or {}
    if u:
        print("\nGPU rentable-now price, USD per GPU-hour, 7-day average (United Compute)")
        for v in u.values():
            base, last = v.get("at_letter") or {}, v.get("latest") or {}
            print(f"  {v.get('name')}: {base.get('avg7')} ({base.get('date')}) -> {last.get('avg7')} ({last.get('date')})  "
                  f"{pct(v.get('change_since_letter'))}  clouds with one to rent: {v.get('clouds_rentable')}, sold out: {v.get('clouds_sold_out')}")

    c = s.get("capex") or {}
    if c:
        print("\nHyperscaler capex, USD billions per quarter")
        for row in (c.get("series") or [])[-5:]:
            print(f"  {json.dumps(row)}")
        print(f"  latest: {json.dumps(c.get('latest'))}  yoy_growth: {json.dumps(c.get('yoy_growth'))}")

    f = s.get("facts") or {}
    if f:
        print("\nPlaceholders for verdict texts (write {name}; the page fills in the value)")
        for k, v in f.items():
            print(f"  {{{k}}}: {v}")
        text = (ROOT / "data" / "predictions.json").read_text(encoding="utf-8")
        for name in sorted(set(re.findall(r"\{(\w+)\}", text)) - set(f)):
            print(f"WARNING: predictions.json uses {{{name}}}, which is not a known placeholder")


if __name__ == "__main__":
    main()
