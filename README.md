# Benchmark divergence during the 2026 Strait of Hormuz disruption: Brent–WTI repricing, export adjustment and basis risk — replication package

Data downloaded 29 Nov 2026; package finalised 22 Dec 2026, for submission to the Journal of Commodity Markets.

## Contents
- `data/` — EIA source files as downloaded on 29 Nov 2026 (daily RBRTE, RWTC, RNGWHHD; weekly WCREXUS2, W_EPC0_SAX_YCUOK_MBBL, WCESTUS1, WCSSTUS1) and FRED copies (DCOILBRENTEU, DCOILWTICO, DHHNGSP). `data/SHA256SUMS.txt` holds checksums of every input file.
- `code/run_all.py` — computes every number, table and figure. It also checks that the EIA and FRED copies agree on every common date from Jan 2025 to May 2026, and stops if they do not.
- `requirements.txt` — package versions used for the published results.
- `outputs/` — results produced by the code (see the map below), including `frozen_daily_2010_2026-05-31.csv`, a frozen daily analysis snapshot.

## Reproduce
    pip install -r requirements.txt
    python3 code/run_all.py
    sha256sum -c data/SHA256SUMS.txt   # optional: confirm identical inputs

The files contain observations after 31 May 2026; the code uses data only up to that cut-off.

## Outputs map
| Manuscript item | File |
|---|---|
| Table 2 (window statistics) | outputs/table2_windows.csv |
| Table 3 Panel A (HAC and block-bootstrap inference; 1-lag HAC and L = 7 results included) | outputs/results.json → "inference" |
| Table 3 Panel B (alternative specifications; HAC intervals in results.json → "robustness") | outputs/table3_robustness.csv |
| Table 4 (historical rank by regime, dollar and relative) | outputs/table4_history.csv, outputs/table4b_history_relative.csv |
| Table 5 (event repricing, cumulative changes, placebo shares) | outputs/table5_events.csv |
| Table 6 (weekly physical indicators) | outputs/table6_physical.csv, outputs/weekly_physical_2026.csv |
| Table A2 (weekly model, 2016–2026; crisis interactions in results.json → "weekly_model_crisis") | outputs/table7_weekly_model.csv |
| Table A3 (2026 weekly lead–lag correlations) | outputs/table8_weekly_leadlag_2026.csv |
| Figs. 1–3 | outputs/fig1_prices_spread_vol.png, fig2_history.png, fig3_physical.png |
| Every number quoted in the text | outputs/results.json |

## Methods notes
- Windows (common Brent–WTI calendar): baseline 2–27 Feb 2026 (n=19); acute 2 Mar–15 Apr 2026 (n=31); follow-up 16 Apr–29 May 2026 (n=30). Analysis cut-off 31 May 2026.
- Historical ranks: each regime is restricted before the 31-observation rolling means are formed; non-overlapping counts are given for all 31 starting offsets.
- Relative spread = 100 × (Brent − WTI) / WTI; the log differential = 100 × (ln Brent − ln WTI). Both are undefined on 20 Apr 2020, when the EIA WTI spot price was negative; rolling windows containing that date are dropped, and a sensitivity check also drops windows containing WTI below $10.
- Inference: OLS of each spread measure on acute and follow-up dummies with Newey–West standard errors (Bartlett kernel, 1, 5 and 10 lags, no finite-sample correction), plus a moving-block bootstrap within each window (blocks of 3, 5, 7 and 10 drawn with replacement, concatenated and truncated to the window length; 10,000 replications; seed 20261222).
- Event placebo distributions: all 264 estimation-window days (calm) and acute-window days at least three sessions from any anchor (crisis).

## Source URLs
- https://www.eia.gov/dnav/pet/hist_xls/RBRTEd.xls, RWTCd.xls; https://www.eia.gov/dnav/ng/hist_xls/RNGWHHDd.xls
- https://www.eia.gov/dnav/pet/hist_xls/<SERIES>w.xls for the weekly series
- https://fred.stlouisfed.org/graph/fredgraph.csv?id=<SERIES>

## Companion paper
The implied-volatility companion paper (Finance Research Letters) has its own repository: https://github.com/Seillab/Hormuz-2026-Oil-Implied-Volatility. The two papers use the same windows and price data; apart from the common window means of Brent and WTI prices, they report no common results.
