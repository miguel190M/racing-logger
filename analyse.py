"""Compare logged bookie prices with Betfair BSP.

Usage: python analyse.py data/2026-12.csv [more.csv] --bf Aus_Thoroughbreds_2026_12_Win.csv [more]
For each race/runner/bookie it takes the last snapshot 0-15 min before the jump, joins Betfair BSP
(venue + local date + race no + saddlecloth no) and reports, per bookie and per market rank:
how often the bookie beat BSP, and the ROI of betting every bookie price >= BSP * (1 + edge).
"""
import argparse, re, numpy as np, pandas as pd

def norm(s): return re.sub(r"[^a-z]", "", str(s).lower())

ap = argparse.ArgumentParser(); ap.add_argument("logs", nargs="+"); ap.add_argument("--bf", nargs="+", required=True)
ap.add_argument("--max-mins", type=float, default=30)
a = ap.parse_args()

L = pd.concat([pd.read_csv(f) for f in a.logs])
L = L[(L.mins_to_jump >= 0) & (L.mins_to_jump <= a.max_mins) & (L.stale.astype(str) != "True") & (L.win_price > 1)]
L = L.sort_values("mins_to_jump").drop_duplicates(["race_id", "number", "bookmaker"])  # closest to jump
L["date"] = pd.to_datetime(L.start_time, utc=True).dt.tz_convert("Australia/Sydney").dt.strftime("%Y-%m-%d")
L["vkey"] = L.venue.map(norm)

B = pd.concat([pd.read_csv(f, low_memory=False) for f in a.bf])
B["BSP"] = pd.to_numeric(B.BSP, errors="coerce")
B = B[B.RESULT.isin(["WINNER", "LOSER"]) & (B.BSP > 1)]
iso = pd.to_datetime(B.EVENT_DATE, format="%Y-%m-%d", errors="coerce")
B["date"] = iso.fillna(pd.to_datetime(B.EVENT_DATE, dayfirst=True, errors="coerce", format="mixed")).dt.strftime("%Y-%m-%d")
B["vkey"] = B.TRACK.map(norm)
B["number"] = B.SELECTION_NAME.str.extract(r"^(\d+)\.")[0].astype(float)
B["won"] = B.RESULT == "WINNER"
B["bf_rank"] = B.groupby("MARKET_ID").BSP.rank(method="first")
B["field"] = B.groupby("MARKET_ID").BSP.transform("size")

M = L.merge(B[["date", "vkey", "RACE_NO", "number", "BSP", "won", "bf_rank", "field"]].rename(columns={"RACE_NO": "race_number", "field": "bf_field"}),
            on=["date", "vkey", "race_number", "number"], how="inner")
print(f"logged rows {len(L)}, matched to Betfair {len(M)} ({M.race_id.nunique()} races)")
unmatched = sorted(set(L.vkey) - set(M.vkey))
if unmatched: print("unmatched venues:", unmatched[:20])

M["ratio"] = M.win_price / M.BSP
rng = np.random.default_rng(0)
def roi(x):
    p = np.where(x.won, x.win_price - 1, -1.0)
    if len(p) < 30: return f"n={len(p)}"
    b = [rng.choice(p, len(p)).mean() for _ in range(1000)]
    return f"n={len(p):5d} ROI {p.mean():+.1%} CI[{np.percentile(b,2.5):+.1%},{np.percentile(b,97.5):+.1%}]"

print("\n== price vs BSP by bookie (median ratio, % of runners where bookie > BSP)")
print(M.groupby("bookmaker").ratio.agg(n="size", median="median", beats_bsp=lambda r: (r > 1).mean()).sort_values("median", ascending=False).round(3).to_string())
for edge in (0.0, 0.05, 0.10, 0.20):
    print(f"\n== bet every bookie price >= BSP x {1+edge:.2f}")
    s = M[M.ratio >= 1 + edge]
    for bk, g in s.groupby("bookmaker"): print(f"  {bk:14s} {roi(g)}")
    print(f"  {'ALL':14s} {roi(s)}")
print("\n== bookie price >= BSP x 1.05, by Betfair rank and field size")
s = M[M.ratio >= 1.05]
for lab, m in [("fields 5-7", s.bf_field.between(5, 7)), ("fields 8+", s.bf_field >= 8)]:
    for k in (1, 2, 3): print(f"  {lab} rank{k}: {roi(s[m & (s.bf_rank == k)])}")
