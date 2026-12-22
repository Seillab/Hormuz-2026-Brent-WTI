"""Brent–WTI benchmark divergence during the 2026 Strait of Hormuz disruption.
Reproduces every number, table and figure in the manuscript from EIA files in ../data.
Run:  python3 -I code/run_all.py   (outputs to ../outputs)
"""
import json, os
import numpy as np, pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import statsmodels.api as sm

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'data'); O = os.path.join(ROOT, 'outputs'); os.makedirs(O, exist_ok=True)

def eia(f):
    x = pd.read_excel(os.path.join(D, f), sheet_name='Data 1', skiprows=2)
    x.columns = ['date', 'v']; x['date'] = pd.to_datetime(x['date'])
    return x.dropna().set_index('date')['v'].astype(float)

# ---------------- data ----------------
brent, wti, hh = eia('RBRTEd.xls'), eia('RWTCd.xls'), eia('RNGWHHDd.xls')
ex, cush, stk, spr = (eia(f) for f in ['WCREXUS2w.xls', 'W_EPC0_SAX_YCUOK_MBBLw.xls', 'WCESTUS1w.xls', 'WCSSTUS1w.xls'])
CUT = '2026-05-31'
# cross-check EIA against FRED copies of the same series (2025 to the cut-off)
def fred(f, col):
    x = pd.read_csv(os.path.join(D, f)); x['observation_date'] = pd.to_datetime(x['observation_date'])
    return pd.to_numeric(x.set_index('observation_date')[col], errors='coerce').dropna()
XCHK = {}
for name, e, f, col in [('brent', brent, 'fred_DCOILBRENTEU.csv', 'DCOILBRENTEU'), ('wti', wti, 'fred_DCOILWTICO.csv', 'DCOILWTICO'), ('henryhub', hh, 'fred_DHHNGSP.csv', 'DHHNGSP')]:
    j = pd.concat([e, fred(f, col)], axis=1, join='inner').loc['2025-01-01':CUT]
    diff = (j.iloc[:, 0] - j.iloc[:, 1]).abs()
    XCHK[name] = dict(n_common=int(len(j)), max_abs_diff=float(diff.max()))
    assert diff.max() < 0.005, f'EIA and FRED {name} disagree'
P = pd.concat({'brent': brent, 'wti': wti}, axis=1, sort=True).dropna().loc[:CUT]
P['spread'] = P.brent - P.wti
S = P.spread
# frozen analysis snapshot
snap = pd.concat({'brent_RBRTE': brent, 'wti_RWTC': wti, 'henryhub_RNGWHHD': hh}, axis=1, sort=True).loc['2010-01-01':CUT]
snap.to_csv(os.path.join(O, 'frozen_daily_2010_2026-05-31.csv'), float_format='%.2f')

WIN = {'Baseline': ('2026-02-01', '2026-02-27'), 'Acute': ('2026-02-28', '2026-04-15'),
       'Follow-up': ('2026-04-16', CUT)}
R = {}

def st(s):
    s = s.dropna()
    return dict(n=int(len(s)), mean=s.mean(), median=s.median(), sd=s.std(), q25=s.quantile(.25),
                q75=s.quantile(.75), min=s.min(), max=s.max(), first=str(s.index.min().date()), last=str(s.index.max().date()))

# ---------------- Table 2: window statistics ----------------
rows = []
for k, (a, z) in WIN.items():
    for name, ser in [('Brent (USD/bbl)', P.brent), ('WTI (USD/bbl)', P.wti), ('Brent–WTI spread (USD/bbl)', S),
                      ('Henry Hub (USD/MMBtu)', hh.loc[:CUT])]:
        d = st(ser.loc[a:z]); d.update(window=k, series=name); rows.append(d)
T2 = pd.DataFrame(rows); T2.to_csv(os.path.join(O, 'table2_windows.csv'), index=False, float_format='%.2f')
R['windows'] = T2.to_dict('records')
R['brent_pct'] = (P.brent.loc['2026-02-28':'2026-04-15'].mean() / P.brent.loc['2026-02-01':'2026-02-27'].mean() - 1) * 100
R['wti_pct'] = (P.wti.loc['2026-02-28':'2026-04-15'].mean() / P.wti.loc['2026-02-01':'2026-02-27'].mean() - 1) * 100
for k, (a, z) in WIN.items():
    R[f'ratio_{k}'] = (P.brent / P.wti).loc[a:z].mean()

# ---------------- Table 3: robustness ----------------
base = S.loc['2026-02-01':'2026-02-27']; acute = S.loc['2026-02-28':'2026-04-15']; fol = S.loc['2026-04-16':CUT]
anchors = pd.to_datetime(['2026-03-02', '2026-03-11', '2026-03-18', '2026-03-19'])
anchors5 = anchors.append(pd.DatetimeIndex(['2026-04-08']))
rob = []
def add(label, s, ref):
    rob.append(dict(spec=label, n=int(s.count()), mean=s.mean(), median=s.median(), q25=s.quantile(.25), q75=s.quantile(.75),
                    change_vs_baseline=s.mean() - ref))
bm = base.mean(); jf = S.loc['2026-01-01':'2026-02-27']
add('Baseline, 2–27 Feb 2026 (main)', base, bm)
add('Baseline, 2 Jan–27 Feb 2026 (alternative)', jf, jf.mean())
add('Acute, 2 Mar–15 Apr (main)', acute, bm)
add('Acute vs Jan–Feb baseline', acute, jf.mean())
add('Acute excluding four event anchors', acute.drop(anchors, errors='ignore'), bm)
add('Acute excluding all five acute anchors', acute.drop(anchors5, errors='ignore'), bm)
_pos = [list(acute.index).index(d) for d in anchors5]
_adj = acute.index[sorted({j for i in _pos for j in (i - 1, i, i + 1) if 0 <= j < len(acute)})]
add('Acute excluding five anchors and adjacent days', acute.drop(_adj), bm)
add('Acute ending 31 Mar', S.loc['2026-02-28':'2026-03-31'], bm)
add('Acute ending 8 Apr (U.S.–Iran ceasefire)', S.loc['2026-02-28':'2026-04-08'], bm)
add('Acute ending 30 Apr', S.loc['2026-02-28':'2026-04-30'], bm)
add('Follow-up, 16 Apr–29 May (main)', fol, bm)
add('Follow-up from 17 Apr (reopening statement)', S.loc['2026-04-17':CUT], bm)
add('Follow-up, May only', S.loc['2026-05-01':CUT], bm)
T3 = pd.DataFrame(rob); T3.to_csv(os.path.join(O, 'table3_robustness.csv'), index=False, float_format='%.2f')
R['robustness'] = T3.to_dict('records')
R['acute_days_above_base_max'] = int((acute > base.max()).sum()); R['base_max'] = base.max()
R['follow_last'] = (str(S.index[-1].date()), float(S.iloc[-1]))
R['acute_max'] = (str(acute.idxmax().date()), float(acute.max()))

# ---------------- Table 4: historical benchmark (sub-sample filtered BEFORE rolling) ----------------
n = int(acute.count())
POS = P.wti > 0                                  # WTI settled below zero on 20 Apr 2020; relative and log measures exclude that date
REL = (100 * (P.brent - P.wti) / P.wti)[POS]    # relative spread, % of WTI
LOG = (100 * (np.log(P.brent[POS]) - np.log(P.wti[POS])))   # log differential x 100
REGIMES = [('All common history (May 1987–Feb 2026)', None, '2026-02-27'),
           ('Congestion era (Jan 2011–Dec 2015)', '2011-01-01', '2015-12-31'),
           ('Post export-ban (Jan 2016–Feb 2026)', '2016-01-01', '2026-02-27'),
           ('Post-repeal, pre-Midland (Jan 2016–May 2023)', '2016-01-01', '2023-05-31'),
           ('WTI Midland in Dated Brent (Jun 2023–Feb 2026)', '2023-06-01', '2026-02-27')]
def hist_rank(series, target):
    out = []
    for lab, a, z in REGIMES:
        seg_ = series.loc[a:z]; rr_ = seg_.rolling(n).mean().dropna()
        offs = [int((rr_.iloc[o::n] >= target).sum()) for o in range(n)]
        out.append(dict(sample=lab, window_len=n, first_window_end=str(rr_.index.min().date()), n_windows=int(len(rr_)),
                        share_windows_ge_acute=float((rr_ >= target).mean()), max_window_mean=float(rr_.max()),
                        max_window_end=str(rr_.idxmax().date()), p99=float(rr_.quantile(.99)),
                        n_nonoverlap=int(len(rr_.iloc[::n])), nonoverlap_ge_min=min(offs), nonoverlap_ge_max=max(offs)))
    return out
hist = S.loc[:'2026-02-27']
T4 = pd.DataFrame(hist_rank(S, acute.mean())); T4.to_csv(os.path.join(O, 'table4_history.csv'), index=False, float_format='%.3f')
R['history'] = T4.to_dict('records')
rel_acute = REL.loc['2026-02-28':'2026-04-15'].mean()
T4r = pd.DataFrame(hist_rank(REL, rel_acute)); T4r.to_csv(os.path.join(O, 'table4b_history_relative.csv'), index=False, float_format='%.3f')
R['history_relative'] = T4r.to_dict('records')
r16 = S.loc['2016-01-01':'2026-02-27'].rolling(n).mean().dropna()
R['post2016_p99'] = float(r16.quantile(.99)); R['post2016_max'] = float(r16.max())
roll = hist.rolling(n).mean().dropna()   # full-history rolling means, used for Fig. 2 only

# ---------------- regime inference: HAC regression and moving-block bootstrap ----------------
smp = P.loc['2026-02-01':CUT].copy()
smp['acute'] = ((smp.index >= '2026-02-28') & (smp.index <= '2026-04-15')).astype(float)
smp['follow'] = (smp.index >= '2026-04-16').astype(float)
measures = {'abs': S.loc[smp.index], 'rel': REL.loc[smp.index], 'log': LOG.loc[smp.index]}
rng = np.random.default_rng(20261222)
def block_boot(x, L, B=10000):
    x = np.asarray(x); m = len(x); k = int(np.ceil(m / L)); starts = rng.integers(0, m - L + 1, size=(B, k))
    idx = (starts[:, :, None] + np.arange(L)).reshape(B, -1)[:, :m]
    return x[idx].mean(axis=1)
INF = {}
for key, y in measures.items():
    X = sm.add_constant(smp[['acute', 'follow']])
    d = dict(n=int(len(y)))
    for lag in (1, 5, 10):
        m = sm.OLS(y.values, X.values).fit(cov_type='HAC', cov_kwds={'maxlags': lag})
        ci = m.conf_int(0.05)
        d[f'lag{lag}'] = dict(const=float(m.params[0]), b_acute=float(m.params[1]), b_follow=float(m.params[2]),
                              se_acute=float(m.bse[1]), se_follow=float(m.bse[2]),
                              ci_acute=[float(ci[1, 0]), float(ci[1, 1])], ci_follow=[float(ci[2, 0]), float(ci[2, 1])],
                              p_acute=float(m.pvalues[1]), p_follow=float(m.pvalues[2]))
    yb, ya, yf = y[smp.acute.eq(0) & smp.follow.eq(0)], y[smp.acute.eq(1)], y[smp.follow.eq(1)]
    for L in (5, 10):
        bb, ba, bf = block_boot(yb, L), block_boot(ya, L), block_boot(yf, L)
        d[f'boot_L{L}'] = dict(ci_acute=[float(np.percentile(ba - bb, 2.5)), float(np.percentile(ba - bb, 97.5))],
                               ci_follow=[float(np.percentile(bf - bb, 2.5)), float(np.percentile(bf - bb, 97.5))],
                               share_acute_le0=float((ba - bb <= 0).mean()))
    d['means'] = dict(base=float(yb.mean()), acute=float(ya.mean()), follow=float(yf.mean()))
    INF[key] = d
R['inference'] = INF
R['fred_check'] = XCHK

# ---------------- Table 5: event repricing ----------------
r = 100 * np.log(P[['brent', 'wti']].where(P[['brent', 'wti']] > 0)).diff(); dS = S.diff()
est = r.loc['2025-01-02':'2026-01-30']; mu = est.mean(); sd_est = est.std(); sd_ds_est = dS.loc['2025-01-02':'2026-01-30'].std()
R['est_window'] = dict(start='2025-01-02', end='2026-01-30', n=int(est.dropna().shape[0]), mu=mu.to_dict(), sd=sd_est.to_dict(), sd_dspread=float(sd_ds_est))
ar = r - mu
trail = ar.rolling(20).std().shift(1); trail_ds = dS.rolling(20).std().shift(1)
EV = [('E1', '2026-03-02', 'First trading day after 28 Feb U.S.–Israeli strikes on Iran (Sat)'),
      ('E2', '2026-03-11', 'IEA coordinated 400 mb stock-release announcement'),
      ('E3', '2026-03-18', 'Strikes on Ras Laffan and South Pars (18 Mar session)'),
      ('E3b', '2026-03-19', 'Timing check: first full session after overnight Ras Laffan damage'),
      ('E4', '2026-04-08', 'First session after 7 Apr U.S.–Iran two-week ceasefire announcement'),
      ('E5', '2026-04-17', 'Iran declares Strait "completely open" during ceasefire')]
idx = list(P.index)
ev = []
for code, d, lab in EV:
    t = idx.index(pd.Timestamp(d))
    row = dict(code=code, date=d, label=lab)
    for c in ['brent', 'wti']:
        row[f'AR_{c}'] = ar[c].iloc[t]
        row[f'z_calm_{c}'] = ar[c].iloc[t] / sd_est[c]
        row[f'z_trail_{c}'] = ar[c].iloc[t] / trail[c].iloc[t]
        row[f'CAR01_{c}'] = ar[c].iloc[t:t + 2].sum(); row[f'CAR02_{c}'] = ar[c].iloc[t:t + 3].sum()
    row['dS'] = dS.iloc[t]; row['dS_z_trail'] = dS.iloc[t] / trail_ds.iloc[t]
    row['dS_01'] = S.iloc[t + 1] - S.iloc[t - 1]; row['dS_02'] = S.iloc[t + 2] - S.iloc[t - 1]
    row['S_prev'] = S.iloc[t - 1]; row['S_t'] = S.iloc[t]
    row['dS_m11'] = S.iloc[t + 1] - S.iloc[t - 2]
    ev.append(row)
# empirical placebo distributions for cumulative spread changes
def cum_changes(dates):
    out = {'dS_00': [], 'dS_01': [], 'dS_02': [], 'dS_m11': []}
    for d_ in dates:
        t_ = idx.index(d_)
        if t_ < 2 or t_ + 2 >= len(idx): continue
        out['dS_00'].append(S.iloc[t_] - S.iloc[t_ - 1]); out['dS_01'].append(S.iloc[t_ + 1] - S.iloc[t_ - 1])
        out['dS_02'].append(S.iloc[t_ + 2] - S.iloc[t_ - 1]); out['dS_m11'].append(S.iloc[t_ + 1] - S.iloc[t_ - 2])
    return {k_: np.array(v_) for k_, v_ in out.items()}
plc_calm = cum_changes(list(S.loc['2025-01-02':'2026-01-30'].index))
_ev5 = pd.to_datetime([e[1] for e in EV if e[0] != 'E3b'])
_excl = set()
for d_ in _ev5:
    t_ = idx.index(d_); _excl.update(idx[t_ - 2:t_ + 3])
plc_crisis = cum_changes([d_ for d_ in S.loc['2026-02-28':'2026-04-15'].index if d_ not in _excl])
for row in ev:
    row['dS_00'] = row['dS']
    for k_ in ('dS_00', 'dS_01', 'dS_02', 'dS_m11'):
        row[f'p_calm_{k_}'] = float((np.abs(plc_calm[k_]) >= abs(row[k_])).mean())
        row[f'p_crisis_{k_}'] = float((np.abs(plc_crisis[k_]) >= abs(row[k_])).mean())
R['placebo_n'] = dict(calm=int(len(plc_calm['dS_00'])), crisis=int(len(plc_crisis['dS_00'])))
T5 = pd.DataFrame(ev); T5.to_csv(os.path.join(O, 'table5_events.csv'), index=False, float_format='%.3f')
R['events'] = T5.to_dict('records')
# magnitude counts among the 27 non-anchor acute observations
na = acute.drop(anchors, errors='ignore').index
mc = {}
for code, d, _ in EV[:4]:
    t = pd.Timestamp(d)
    mc[code] = dict(n_nonanchor=int(len(na)),
                    larger_abs_dS=int((dS.loc[na].abs() > abs(dS.loc[t])).sum()),
                    larger_abs_AR_brent=int((ar.brent.loc[na].abs() > abs(ar.brent.loc[t])).sum()),
                    larger_abs_AR_wti=int((ar.wti.loc[na].abs() > abs(ar.wti.loc[t])).sum()))
R['magnitude_counts'] = mc

# ---------------- volatility (20-obs, daily %) ----------------
vol = r.rolling(20).std()
vol_ds = dS.rolling(20).std()
R['vol'] = dict(brent_base=float(vol.brent.loc['2026-02-27']), wti_base=float(vol.wti.loc['2026-02-27']),
                brent_peak=float(vol.brent.loc['2026-02-28':CUT].max()), brent_peak_date=str(vol.brent.loc['2026-02-28':CUT].idxmax().date()),
                wti_peak=float(vol.wti.loc['2026-02-28':CUT].max()), wti_peak_date=str(vol.wti.loc['2026-02-28':CUT].idxmax().date()),
                dS_base=float(vol_ds.loc['2026-02-27']), dS_peak=float(vol_ds.loc['2026-02-28':CUT].max()),
                dS_peak_date=str(vol_ds.loc['2026-02-28':CUT].idxmax().date()),
                brent_end=float(vol.brent.iloc[-1]), wti_end=float(vol.wti.iloc[-1]))

# ---------------- Table 6: physical indicators (EIA weekly) ----------------
Wk = pd.concat({'exports_kbd': ex, 'cushing_mb': cush / 1000, 'commercial_mb': stk / 1000, 'spr_mb': spr / 1000},
               axis=1, sort=True).loc['2026-01-02':'2026-05-29']
sw = S.resample('W-FRI').mean().rename('spread_week')
Wk = Wk.join(sw)
Wk.to_csv(os.path.join(O, 'weekly_physical_2026.csv'), float_format='%.2f')
ph = []
for k, (a, z) in {'Baseline (Feb)': ('2026-02-06', '2026-02-27'), 'Acute (6 Mar–17 Apr)': ('2026-03-06', '2026-04-17'),
                  'Follow-up (24 Apr–29 May)': ('2026-04-24', '2026-05-29')}.items():
    w = Wk.loc[a:z]
    ph.append(dict(period=k, weeks=int(len(w)), exports_mean_kbd=w.exports_kbd.mean(), exports_max_kbd=w.exports_kbd.max(),
                   cushing_end_mb=w.cushing_mb.iloc[-1], cushing_change_mb=w.cushing_mb.iloc[-1] - Wk.cushing_mb.shift(1).loc[a],
                   commercial_end_mb=w.commercial_mb.iloc[-1], spr_change_mb=w.spr_mb.iloc[-1] - Wk.spr_mb.shift(1).loc[a],
                   spread_mean=w.spread_week.mean()))
T6 = pd.DataFrame(ph); T6.to_csv(os.path.join(O, 'table6_physical.csv'), index=False, float_format='%.2f')
R['physical'] = T6.to_dict('records')
exc = ex.loc[:CUT]
R['exports_record'] = dict(value=float(exc.max()), week=str(exc.idxmax().date()), prev_record=float(ex.loc[:'2025'].max()),
                           prev_record_week=str(ex.loc[:'2025'].idxmax().date()))
R['cushing'] = dict(feb27=float(cush.loc['2026-02-27'] / 1000), peak=float(cush.loc['2026-03':'2026-05'].max() / 1000),
                    peak_week=str(cush.loc['2026-03':'2026-05'].idxmax().date()), may29=float(cush.loc['2026-05-29'] / 1000))
R['spr'] = dict(feb27=float(spr.loc['2026-02-27'] / 1000), may29=float(spr.loc['2026-05-29'] / 1000),
                first_draw_week=None)
_dr = spr.loc['2026-03':CUT].diff()
_q = _dr[_dr < -100]
R['spr']['first_draw_week'] = str(_q.index[0].date()) if len(_q) else None
# lead-lag correlation (descriptive): weekly spread vs exports in following week
c = Wk[['spread_week', 'exports_kbd', 'cushing_mb']].copy()
R['corr_spread_exports_lead2'] = float(c.spread_week.corr(c.exports_kbd.shift(-2)))
R['corr_spread_exports_lead2_n'] = int(pd.concat([c.spread_week, c.exports_kbd.shift(-2)], axis=1).dropna().shape[0])
R['corr_spread_exports_same'] = float(c.spread_week.corr(c.exports_kbd))
R['corr_spread_cushing'] = float(c.spread_week.corr(c.cushing_mb))
R['hh_jan_peak'] = (str(hh.loc['2026-01'].idxmax().date()), float(hh.loc['2026-01'].max()))

# weekly-boundary sensitivity: acute weeks ending 10 Apr (drops week ending 17 Apr, which contains 16-17 Apr)
w2 = Wk.loc['2026-03-06':'2026-04-10']
R['physical_alt_acute_to_0410'] = dict(weeks=int(len(w2)), exports_mean_kbd=float(w2.exports_kbd.mean()),
                                       cushing_end_mb=float(w2.cushing_mb.iloc[-1]), spread_mean=float(w2.spread_week.mean()))

# ---------------- extended weekly model, Jan 2016 - May 2026 (Fri-ending weeks) ----------------
WL = pd.concat({'spread': S.resample('W-FRI').mean(), 'cush': cush / 1000, 'exp': ex / 1000, 'comm': stk / 1000},
               axis=1, sort=True).loc['2016-01-01':CUT].dropna()
WL['ds'] = WL.spread.diff()
for v in ('cush', 'exp', 'comm'): WL['d' + v] = WL[v].diff()
WL['ds_l1'] = WL.ds.shift(1); WL['dcush_l1'] = WL.dcush.shift(1); WL['dexp_l1'] = WL.dexp.shift(1)
WL['dexp_l2'] = WL.dexp.shift(2); WL['dcush_l2'] = WL.dcush.shift(2)
WM = {}
specs = {'lag1': ['ds_l1', 'dcush_l1', 'dexp_l1'], 'lag1_2': ['ds_l1', 'dcush_l1', 'dcush_l2', 'dexp_l1', 'dexp_l2']}
for nm, cols in specs.items():
    for per, (a, z) in {'2016-2026': ('2016-01-01', CUT), '2016-May2023': ('2016-01-01', '2023-05-31'), 'Jun2023-2026': ('2023-06-01', CUT)}.items():
        dd = WL.loc[a:z, ['ds'] + cols].dropna()
        m = sm.OLS(dd.ds, sm.add_constant(dd[cols])).fit(cov_type='HAC', cov_kwds={'maxlags': 4})
        WM[f'{nm}|{per}'] = dict(n=int(m.nobs), r2=float(m.rsquared), coef={c_: float(m.params[c_]) for c_ in cols},
                                 t={c_: float(m.tvalues[c_]) for c_ in cols}, p={c_: float(m.pvalues[c_]) for c_ in cols})
R['weekly_model'] = WM
R['weekly_level_corr_spread_cushing_2016_2026'] = float(WL.spread.corr(WL.cush))
pd.DataFrame([dict(spec=k_, n=v_['n'], r2=v_['r2'], **{f'b_{c_}': v_['coef'][c_] for c_ in v_['coef']},
                   **{f't_{c_}': v_['t'][c_] for c_ in v_['t']}) for k_, v_ in WM.items()]).to_csv(
    os.path.join(O, 'table7_weekly_model.csv'), index=False, float_format='%.3f')
json.dump(R, open(os.path.join(O, 'results.json'), 'w'), indent=1, default=float)

# ---------------- figures ----------------
BLUE, ORANGE, AQUA, INK, INK2 = '#257de0', '#f47230', '#00b894', '#191919', '#666666'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9, 'axes.edgecolor': '#999999',
                     'axes.labelcolor': INK, 'xtick.color': INK2, 'ytick.color': INK2,
                     'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True,
                     'grid.color': '#e6e6e6', 'grid.linewidth': 0.6})
def shade(ax):
    ax.axvspan(pd.Timestamp('2026-02-01'), pd.Timestamp('2026-02-27'), color='#efefef', lw=0)
    ax.axvspan(pd.Timestamp('2026-02-28'), pd.Timestamp('2026-04-15'), color='#f8dccd', lw=0, alpha=.55)
    for d in ['2026-03-02', '2026-03-11', '2026-03-18', '2026-04-08', '2026-04-17']:
        ax.axvline(pd.Timestamp(d), color=INK2, lw=.7, ls=':')
seg = P.loc['2026-01-02':CUT]
fig, ax = plt.subplots(3, 1, figsize=(7.2, 7.6), sharex=True, gridspec_kw=dict(height_ratios=[1.3, 1, .8]))
shade(ax[0]); ax[0].plot(seg.index, seg.brent, color=BLUE, lw=2, label='Brent (EIA RBRTE)')
ax[0].plot(seg.index, seg.wti, color=ORANGE, lw=2, ls='--', label='WTI Cushing (EIA RWTC)')
ax[0].set_ylabel('USD per barrel'); ax[0].legend(frameon=False, loc='upper left')
ax[0].set_title('(a) Spot prices', loc='left', fontsize=9, color=INK)
shade(ax[1]); ax[1].plot(seg.index, seg.spread, color=INK, lw=2)
for k, (a, z) in WIN.items():
    m = S.loc[a:z].mean(); ax[1].hlines(m, pd.Timestamp(a), pd.Timestamp(z), color=BLUE, lw=2)
    ax[1].text(pd.Timestamp(a), m + 1.0, f'mean {m:.2f}', fontsize=8, color=INK)
ax[1].set_ylabel('USD per barrel'); ax[1].set_title('(b) Same-date Brent–WTI spread and window means', loc='left', fontsize=9, color=INK)
vs = vol_ds.loc['2026-01-02':CUT]
shade(ax[2]); ax[2].plot(vs.index, vs, color=INK, lw=2)
ax[2].set_ylabel('USD per barrel'); ax[2].set_title('(c) 20-observation rolling s.d. of daily spread changes (basis risk)', loc='left', fontsize=9, color=INK)
ax[2].xaxis.set_major_formatter(mdates.DateFormatter('%d %b')); ax[2].xaxis.set_major_locator(mdates.MonthLocator())
for code_, d_ in [('E1', '2026-03-02'), ('E2', '2026-03-11'), ('E3', '2026-03-18'), ('E4', '2026-04-08'), ('E5', '2026-04-17')]:
    ax[0].text(pd.Timestamp(d_), ax[0].get_ylim()[1], code_, fontsize=7, color=INK2, ha='center', va='bottom')
fig.text(0.01, 0.005, 'Grey: baseline (2–27 Feb). Shaded: acute window (2 Mar–15 Apr). Dotted lines: E1–E5 event anchors (Table 5).', fontsize=7.5, color=INK2)
fig.tight_layout(rect=(0, 0.02, 1, 1)); fig.savefig(os.path.join(O, 'fig1_prices_spread_vol.png'), dpi=300); plt.close(fig)

fig, ax = plt.subplots(figsize=(7.2, 3.4))
rr = roll.loc['2011-01-01':]
ax.plot(rr.index, rr, color=BLUE, lw=1.4, label=f'Rolling {n}-observation mean spread')
ax.axhline(acute.mean(), color=INK, lw=1.2, ls='--', label=f'2026 acute-window mean ({acute.mean():.2f})')
ax.axvline(pd.Timestamp('2015-12-18'), color=INK2, lw=.8, ls=':'); ax.text(pd.Timestamp('2016-02-01'), 24, 'U.S. export ban lifted\n(18 Dec 2015)', fontsize=7.5, color=INK2)
ax.axvline(pd.Timestamp('2023-06-01'), color=INK2, lw=.8, ls=':'); ax.text(pd.Timestamp('2023-07-01'), 16, 'WTI Midland in\nDated Brent\n(Jun 2023)', fontsize=7.5, color=INK2)
ax.set_ylabel('USD per barrel'); ax.legend(frameon=False, loc='upper right', fontsize=8)
fig.tight_layout(); fig.savefig(os.path.join(O, 'fig2_history.png'), dpi=300); plt.close(fig)

wk = Wk.loc['2026-01-02':'2026-05-29']
fig, ax = plt.subplots(4, 1, figsize=(7.2, 8.2), sharex=True)
for a in ax:
    a.axvspan(pd.Timestamp('2026-02-28'), pd.Timestamp('2026-04-15'), color='#f8dccd', lw=0, alpha=.55)
ax[0].plot(wk.index, wk.spread_week, color=INK, lw=2, marker='o', ms=4); ax[0].set_ylabel('USD/bbl')
ax[0].set_title('(a) Weekly mean Brent–WTI spread', loc='left', fontsize=9, color=INK)
ax[1].bar(wk.index, wk.exports_kbd, width=5, color=BLUE); ax[1].set_ylabel('thousand b/d')
ax[1].axhline(R['exports_record']['prev_record'], color=INK2, lw=.8, ls='--'); ax[1].text(wk.index[0], R['exports_record']['prev_record'] + 120, 'pre-2026 weekly record', fontsize=7.5, color=INK2)
ax[1].set_title('(b) U.S. crude oil exports (EIA WCREXUS2)', loc='left', fontsize=9, color=INK)
ax[2].plot(wk.index, wk.cushing_mb, color=ORANGE, lw=2, marker='o', ms=4, label='Cushing stocks (W_EPC0_SAX_YCUOK_MBBL)')
ax[2].set_ylabel('million barrels'); ax[2].set_title('(c) Cushing, OK crude stocks', loc='left', fontsize=9, color=INK)
ax[3].plot(wk.index, wk.spr_mb, color=AQUA, lw=2, marker='o', ms=4); ax[3].set_ylabel('million barrels')
ax[3].set_title('(d) Strategic Petroleum Reserve stocks (EIA WCSSTUS1)', loc='left', fontsize=9, color=INK)
ax[3].xaxis.set_major_formatter(mdates.DateFormatter('%d %b')); ax[3].xaxis.set_major_locator(mdates.MonthLocator())
fig.tight_layout(); fig.savefig(os.path.join(O, 'fig3_physical.png'), dpi=300); plt.close(fig)
print('done')
