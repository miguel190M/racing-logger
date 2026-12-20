# racing-logger
Snapshots AU thoroughbred win prices for every bookie on PuntersEdge (free tier) every 30 min
and stores them in `data/YYYY-MM.csv`. Credit use: 2 per run, about 1,490 a month (free tier = 1,500); runs skip
themselves when fewer than 60 credits are left.

Analysis (once Betfair's monthly `Aus_Thoroughbreds_YYYY_MM_Win.csv` is out):
`python analyse.py data/2026-12.csv data/2027-01.csv --bf Aus_Thoroughbreds_2026_12_Win.csv Aus_Thoroughbreds_2027_01_Win.csv`

Secret needed: `PE_API_KEY` (repo Settings → Secrets and variables → Actions).
