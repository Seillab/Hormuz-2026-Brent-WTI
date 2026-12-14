# Brent–WTI benchmark divergence during the 2026 Strait of Hormuz disruption — replication package

Data downloaded 29 Nov 2026; package finalised 12 Dec 2026, for submission to the Journal of Commodity Markets.

## Contents
- `data/` — EIA source files as downloaded on 29 Nov 2026 (daily RBRTE, RWTC, RNGWHHD; weekly WCREXUS2, W_EPC0_SAX_YCUOK_MBBL, WCESTUS1, WCSSTUS1, WCRFPUS2) and FRED copies (DCOILBRENTEU, DCOILWTICO, DHHNGSP) used for cross-checking.
- `code/run_all.py` — computes every number, table (outputs/table*.csv, results.json) and figure (outputs/fig*.png).
- `outputs/frozen_daily_2010_2026-05-31.csv` — frozen daily analysis snapshot.

## Reproduce
    pip install pandas numpy matplotlib xlrd
    python3 code/run_all.py

## Source URLs
- https://www.eia.gov/dnav/pet/hist_xls/RBRTEd.xls, RWTCd.xls; https://www.eia.gov/dnav/ng/hist_xls/RNGWHHDd.xls
- https://www.eia.gov/dnav/pet/hist_xls/<SERIES>w.xls for the weekly series
- https://fred.stlouisfed.org/graph/fredgraph.csv?id=<SERIES>

## Windows (common Brent–WTI calendar)
Baseline 2–27 Feb 2026 (n=19); acute 2 Mar–15 Apr 2026 (n=31); follow-up 16 Apr–29 May 2026 (n=30). Analysis cut-off 31 May 2026.

## Companion paper
The implied-volatility companion paper (Finance Research Letters) has its own repository: https://github.com/Seillab/Hormuz-2026-Oil-Implied-Volatility. The two papers share windows and price data but report no common results.
