"""Racing price logger: snapshots AU thoroughbred bookie win prices from PuntersEdge (free tier).

Each run (every 30 min via GitHub Actions) calls next-to-go once (2 credits) and appends one row
per race/runner/bookmaker for races jumping within the next 60 min to data/YYYY-MM.csv.
Later, analyse.py joins these with Betfair BSP from the monthly Aus_Thoroughbreds_YYYY_MM_Win.csv.
"""
import csv, datetime as dt, os, pathlib, sys, requests

BASE = "https://api.puntersedge.online/v1"
KEY = os.environ.get("PE_API_KEY", "")
MIN_CREDITS_LEFT = int(os.environ.get("MIN_CREDITS_LEFT", "60"))
WINDOW = (-2, 60)  # minutes to jump to keep
COLS = ["snap_utc", "race_id", "venue", "race_number", "start_time", "mins_to_jump", "country", "distance_m",
        "track_condition", "field", "number", "runner", "bookmaker", "win_price", "place_price", "open_price",
        "age_seconds", "stale"]
H = {"X-API-Key": KEY}


def credits_left():
    try:
        u = requests.get(f"{BASE}/usage", headers=H, timeout=30).json()  # 0 credits
        for k in ("credits_remaining", "remaining", "credits_left"):
            if k in u: return u[k], u
        q = u.get("quota") or u.get("credits") or {}
        if isinstance(q, dict):
            for k in ("remaining", "left"):
                if k in q: return q[k], u
        return None, u
    except Exception as e:
        return None, {"error": str(e)}


def rows_from(races, now):
    out = []
    for race in races:
        try:
            st = dt.datetime.fromisoformat(race["start_time"].replace("Z", "+00:00"))
        except Exception:
            continue
        mins = (st - now).total_seconds() / 60
        if not (WINDOW[0] <= mins <= WINDOW[1]):
            continue
        runners = race.get("runners") or []
        field = sum(1 for r in runners if r.get("bookmakers"))
        for ru in runners:
            for b in ru.get("bookmakers") or []:
                out.append([now.isoformat(timespec="seconds"), race.get("race_id"), race.get("venue"),
                            race.get("race_number"), race.get("start_time"), round(mins, 2), race.get("country"),
                            race.get("distance_m"), race.get("track_condition"), field, ru.get("number"),
                            ru.get("name"), b.get("key"), b.get("win_price"), b.get("place_price"),
                            b.get("open_price"), b.get("age_seconds"), b.get("stale")])
    return out


def main():
    if not KEY:
        sys.exit("PE_API_KEY not set")
    left, usage = credits_left()
    if left is not None and left < MIN_CREDITS_LEFT:
        print(f"only {left} credits left - skipping"); return
    now = dt.datetime.now(dt.timezone.utc)
    r = requests.get(f"{BASE}/racing/next-to-go", headers=H, timeout=60,
                     params={"categories": "horse", "country": "AU", "num_races": 20})
    if r.status_code == 429:
        print("rate limited, retry-after", r.headers.get("Retry-After")); return
    r.raise_for_status()
    races = r.json()
    if isinstance(races, dict):
        races = races.get("races") or races.get("data") or []
    rows = rows_from(races, now)
    f = pathlib.Path("data") / f"{now:%Y-%m}.csv"
    f.parent.mkdir(exist_ok=True)
    new = not f.exists()
    with f.open("a", newline="") as fh:
        w = csv.writer(fh)
        if new: w.writerow(COLS)
        w.writerows(rows)
    print(f"{now:%H:%M}Z races={len(races)} rows={len(rows)} credits_left={left}")
    import json
    def scrub(x):
        if isinstance(x, dict): return {k: ("***" if "key" in k.lower() and isinstance(v, str) else scrub(v)) for k, v in x.items()}
        if isinstance(x, list): return [scrub(i) for i in x[:10]]
        return x
    pathlib.Path("data/usage_latest.json").write_text(json.dumps(scrub(usage), indent=1, default=str))
    with open("data/usage.log", "a") as fh:
        fh.write(f"{now.isoformat(timespec='minutes')} rows={len(rows)} credits_left={left}\n")


if __name__ == "__main__":
    main()
