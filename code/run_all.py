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
gulf, refu = eia('WCESTP31w.xls'), eia('WPULEUS3w.xls')   # Gulf Coast (PADD 3) commercial crude stocks; U.S. refinery utilisation (%)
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

POS = P.wti > 0                                  # EIA WTI spot was negative on 20 Apr 2020; relative and log measures are undefined there
REL = (100 * (P.brent - P.wti) / P.wti).where(POS)              # relative spread, % of WTI (same calendar, NaN where undefined)
LOG = (100 * (np.log(P.brent.where(POS)) - np.log(P.wti.where(POS))))   # log differential x 100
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
                      ('Relative spread (% of WTI)', REL), ('Log differential (x100)', LOG), ('Henry Hub (USD/MMBtu)', hh.loc[:CUT])]:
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
REGIMES = [('All common history (May 1987–Feb 2026)', None, '2026-02-27'),
           ('Congestion era (Jan 2011–Dec 2015)', '2011-01-01', '2015-12-31'),
           ('Post export-ban (Jan 2016–Feb 2026)', '2016-01-01', '2026-02-27'),
           ('Post-repeal, pre-Midland (Jan 2016–May 2023)', '2016-01-01', '2023-05-31'),
           ('WTI Midland in Dated Brent (Jun 2023–Feb 2026)', '2023-06-01', '2026-02-27')]
def hist_rank(series, target):
    out = []
    for lab, a, z in REGIMES:
        seg_ = series.loc[a:z]; rr_ = seg_.rolling(n).mean().dropna()   # windows containing an undefined value are dropped
        offs = [int((rr_.iloc[o::n] >= target).sum()) for o in range(n)]
        dens = [int(len(rr_.iloc[o::n])) for o in range(n)]
        out.append(dict(sample=lab, window_len=n, first_window_end=str(rr_.index.min().date()), n_windows=int(len(rr_)),
                        share_windows_ge_acute=float((rr_ >= target).mean()), max_window_mean=float(rr_.max()),
                        max_window_end=str(rr_.idxmax().date()), p99=float(rr_.quantile(.99)),
                        n_nonoverlap=int(len(rr_.iloc[::n])), n_nonoverlap_min=min(dens), n_nonoverlap_max=max(dens),
                        nonoverlap_ge_min=min(offs), nonoverlap_ge_max=max(offs)))
    return out
hist = S.loc[:'2026-02-27']
T4 = pd.DataFrame(hist_rank(S, acute.mean())); T4.to_csv(os.path.join(O, 'table4_history.csv'), index=False, float_format='%.3f')
R['history'] = T4.to_dict('records')
rel_acute = REL.loc['2026-02-28':'2026-04-15'].mean()
T4r = pd.DataFrame(hist_rank(REL, rel_acute)); T4r.to_csv(os.path.join(O, 'table4b_history_relative.csv'), index=False, float_format='%.3f')
R['history_relative'] = T4r.to_dict('records')
REL_lo = REL.where(P.wti >= 10)   # sensitivity: also drop windows containing WTI below $10 (20-21 Apr 2020)
R['history_relative_excl_wti_lt10'] = hist_rank(REL_lo, rel_acute)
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
    for L in (3, 5, 7, 10):
        bb, ba, bf = block_boot(yb, L), block_boot(ya, L), block_boot(yf, L)
        d[f'boot_L{L}'] = dict(ci_acute=[float(np.percentile(ba - bb, 2.5)), float(np.percentile(ba - bb, 97.5))],
                               ci_follow=[float(np.percentile(bf - bb, 2.5)), float(np.percentile(bf - bb, 97.5))],
                               share_acute_le0=float((ba - bb <= 0).mean()))
    d['means'] = dict(base=float(yb.mean()), acute=float(ya.mean()), follow=float(yf.mean()))
    INF[key] = d
R['inference'] = INF
def diff_ci(win, base_=('2026-02-01', '2026-02-27'), lag=5):
    yb_, yw_ = S.loc[base_[0]:base_[1]], win
    y_ = pd.concat([yb_, yw_]); d_ = np.r_[np.zeros(len(yb_)), np.ones(len(yw_))]
    m_ = sm.OLS(y_.values, sm.add_constant(d_)).fit(cov_type='HAC', cov_kwds={'maxlags': lag})
    c_ = m_.conf_int(0.05)[1]; return [float(c_[0]), float(c_[1])]
_specwin = {'Acute, 2 Mar–15 Apr (main)': acute, 'Acute excluding four event anchors': acute.drop(anchors, errors='ignore'),
            'Acute excluding all five acute anchors': acute.drop(anchors5, errors='ignore'),
            'Acute excluding five anchors and adjacent days': acute.drop(_adj), 'Acute ending 31 Mar': S.loc['2026-02-28':'2026-03-31'],
            'Acute ending 8 Apr (U.S.–Iran ceasefire)': S.loc['2026-02-28':'2026-04-08'], 'Acute ending 30 Apr': S.loc['2026-02-28':'2026-04-30'],
            'Follow-up, 16 Apr–29 May (main)': fol, 'Follow-up from 17 Apr (reopening statement)': S.loc['2026-04-17':CUT],
            'Follow-up, May only': S.loc['2026-05-01':CUT]}
for r_ in R['robustness']:
    if r_['spec'] in _specwin: r_['ci_hac5'] = diff_ci(_specwin[r_['spec']])
    elif r_['spec'] == 'Acute vs Jan–Feb baseline': r_['ci_hac5'] = diff_ci(acute, base_=('2026-01-01', '2026-02-27'))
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
        row[f'r_{c}'] = r[c].iloc[t]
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
na = acute.drop(anchors5, errors='ignore').index   # 26 acute observations that are not anchor dates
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
Wk = pd.concat({'exports_kbd': ex, 'cushing_mb': cush / 1000, 'commercial_mb': stk / 1000, 'spr_mb': spr / 1000,
                'gulf_mb': gulf / 1000, 'refutil_pct': refu}, axis=1, sort=True).loc['2026-01-02':'2026-05-29']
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
                   gulf_end_mb=w.gulf_mb.iloc[-1], gulf_change_mb=w.gulf_mb.iloc[-1] - Wk.gulf_mb.shift(1).loc[a], refutil_mean=w.refutil_pct.mean(),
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

# ---------------- Gulf Coast stocks: historical context of the acute build ----------------
g = gulf.loc['2016-01-01':CUT] / 1000
_k = 7   # 27 Feb -> 17 Apr is seven weekly changes
chg7 = (g - g.shift(_k)).dropna()
_acute7 = float(g.loc['2026-04-17'] - g.loc['2026-02-27'])
_hist7 = chg7.loc[:'2026-02-27']
R['gulf'] = dict(feb27=float(g.loc['2026-02-27']), apr17=float(g.loc['2026-04-17']), peak=float(g.loc['2026-03':CUT].max()),
                 peak_week=str(g.loc['2026-03':CUT].idxmax().date()), may29=float(g.loc['2026-05-29']), build_7w=_acute7,
                 hist_n=int(len(_hist7)), hist_share_ge=float((_hist7 >= _acute7).mean()), hist_max=float(_hist7.max()),
                 hist_max_end=str(_hist7.idxmax().date()), hist_p99=float(_hist7.quantile(.99)))
_c7 = (cush.loc['2016-01-01':CUT] / 1000); _c7 = (_c7 - _c7.shift(_k)).dropna()
R['cushing_build_7w'] = dict(value=float(cush.loc['2026-04-17'] / 1000 - cush.loc['2026-02-27'] / 1000),
                             hist_share_ge=float((_c7.loc[:'2026-02-27'] >= float(cush.loc['2026-04-17'] / 1000 - cush.loc['2026-02-27'] / 1000)).mean()))
R['refutil'] = dict(feb_mean=float(refu.loc['2026-02-06':'2026-02-27'].mean()), acute_mean=float(refu.loc['2026-03-06':'2026-04-17'].mean()),
                    acute_min=float(refu.loc['2026-03-06':'2026-04-17'].min()), acute_max=float(refu.loc['2026-03-06':'2026-04-17'].max()))

# ---------------- benchmark cascade: monthly Brent-Dubai (IMF via FRED) ----------------
def fredm(f):
    x = pd.read_csv(os.path.join(D, f)); x['observation_date'] = pd.to_datetime(x['observation_date'])
    return pd.to_numeric(x.set_index('observation_date').iloc[:, 0], errors='coerce').dropna()
dub, bimf = fredm('fred_POILDUBUSDM.csv'), fredm('fred_POILBREUSDM.csv')
BD = (bimf - dub).dropna()
BWm = S.resample('MS').mean()   # monthly mean of the daily EIA Brent-WTI spread
CAS = pd.concat({'brent_imf': bimf, 'dubai_imf': dub, 'brent_minus_dubai': BD, 'brent_minus_wti_eia': BWm}, axis=1, sort=True).loc['2024-01-01':'2026-07-01']
CAS.to_csv(os.path.join(O, 'table9_benchmark_cascade_monthly.csv'), float_format='%.2f')
_h = BD.loc[:'2026-02-01']
R['cascade'] = dict(hist_start=str(_h.index.min().date()), hist_n=int(len(_h)), hist_min=float(_h.min()), hist_min_month=str(_h.idxmin().date())[:7],
                    hist_max=float(_h.max()), hist_max_month=str(_h.idxmax().date())[:7], hist_sd=float(_h.std()), hist_mean=float(_h.mean()),
                    post2016_min=float(_h.loc['2016':].min()), post2016_max=float(_h.loc['2016':].max()),
                    months={str(k.date())[:7]: dict(brent=float(v.brent_imf), dubai=float(v.dubai_imf), bd=float(v.brent_minus_dubai), bw=(None if pd.isna(v.brent_minus_wti_eia) else float(v.brent_minus_wti_eia)))
                            for k, v in CAS.loc['2026-01-01':'2026-07-01'].iterrows()})

# ---------------- destination of U.S. crude exports (EIA monthly, by country) ----------------
XD = pd.read_excel(os.path.join(D, 'PET_MOVE_EXPC_A_EPC0_EEX_MBBLPD_M.xls'), sheet_name='Data 1', skiprows=2)
XD['Date'] = pd.to_datetime(XD['Date']); XD = XD.set_index('Date')
XD.columns = [c.replace('U.S. Exports to ', '').replace(' of Crude Oil (Thousand Barrels per Day)', '').replace('U.S. Exports', 'Total') for c in XD.columns]
EUROPE = {'Belarus', 'Belgium', 'Bulgaria', 'Croatia', 'Denmark', 'Finland', 'France', 'Georgia', 'Germany', 'Gibraltar', 'Greece', 'Ireland', 'Italy',
          'Lithuania', 'Malta', 'Netherlands', 'Norway', 'Poland', 'Portugal', 'Russia', 'Spain', 'Sweden', 'Switzerland', 'Turkiye', 'Ukraine', 'United Kingdom'}
ASIA = {'Australia', 'British Indian Ocean Territory', 'China', 'Hong Kong', 'India', 'Indonesia', 'Japan', 'Korea', 'Malaysia', 'New Zealand', 'Pakistan',
        'Philippines', 'Singapore', 'Sri Lanka', 'Taiwan', 'Thailand', 'Vietnam'}
AMER = {'Argentina', 'Aruba', 'Bahama Islands', 'Bermuda', 'Brazil', 'Canada', 'Cayman Islands', 'Chile', 'Colombia', 'Costa Rica', 'Curacao', 'Dominica',
        'Dominican Republic', 'El Salvador', 'Guatemala', 'Honduras', 'Jamaica', 'Martinique', 'Mexico', 'Netherlands Antilles', 'Nicaragua', 'Panama', 'Peru',
        'Puerto Rico', 'Saint Lucia', 'Trinidad and Tobago', 'Uruguay', 'Venezuela', 'Virgin Islands'}
cty = [c for c in XD.columns if c != 'Total']
reg = {c: ('Europe' if c in EUROPE else 'Asia–Oceania' if c in ASIA else 'Americas' if c in AMER else 'Other') for c in cty}
XR = XD[cty].fillna(0).T.groupby(reg).sum().T.loc['2025-01-01':]
XR['Total'] = XD['Total'].loc['2025-01-01':]
assert (XR[['Europe', 'Asia–Oceania', 'Americas', 'Other']].sum(axis=1) - XR.Total).abs().max() <= 5, 'regions do not add up to total (beyond rounding)'
XR.to_csv(os.path.join(O, 'table10_exports_by_region_monthly.csv'), float_format='%.0f')
_m = lambda a, z: XR.loc[a:z].mean()
base_x, acute_x = _m('2025-12-01', '2026-02-28'), _m('2026-04-01', '2026-05-31')
R['export_dest'] = dict(last_month=str(XR.index.max().date())[:7], other_countries=sorted([c for c, r_ in reg.items() if r_ == 'Other' and XD[c].loc['2025':].fillna(0).sum() > 0]),
                        base=base_x.to_dict(), aprmay=acute_x.to_dict(),
                        months={str(k.date())[:7]: v.to_dict() for k, v in XR.loc['2026-01-01':'2026-07-31'].iterrows()},
                        japan_korea_aprmay=float(XD[['Japan', 'Korea']].loc['2026-04-01':'2026-05-31'].sum(axis=1).mean()),
                        japan_korea_base=float(XD[['Japan', 'Korea']].loc['2025-12-01':'2026-02-28'].fillna(0).sum(axis=1).mean()))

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
        WM[f'{nm}|{per}'] = dict(n=int(m.nobs), r2=float(m.rsquared), const=float(m.params['const']), const_t=float(m.tvalues['const']),
                                 se={c_: float(m.bse[c_]) for c_ in cols}, coef={c_: float(m.params[c_]) for c_ in cols},
                                 t={c_: float(m.tvalues[c_]) for c_ in cols}, p={c_: float(m.pvalues[c_]) for c_ in cols})
R['weekly_model'] = WM
R['weekly_level_corr_spread_cushing_2016_2026'] = float(WL.spread.corr(WL.cush))
pd.DataFrame([dict(spec=k_, n=v_['n'], r2=v_['r2'], **{f'b_{c_}': v_['coef'][c_] for c_ in v_['coef']},
                   **{f't_{c_}': v_['t'][c_] for c_ in v_['t']}) for k_, v_ in WM.items()]).to_csv(
    os.path.join(O, 'table7_weekly_model.csv'), index=False, float_format='%.3f')
# ---------------- 2026 weekly correlations with confidence intervals ----------------
def corr_ci(x, y):
    d_ = pd.concat([x, y], axis=1).dropna(); n_ = len(d_)
    rr = float(d_.iloc[:, 0].corr(d_.iloc[:, 1]))
    if n_ < 4: return dict(r=rr, n=n_, lo=None, hi=None)
    z_ = np.arctanh(rr); se_ = 1 / np.sqrt(n_ - 3)
    return dict(r=rr, n=n_, lo=float(np.tanh(z_ - 1.96 * se_)), hi=float(np.tanh(z_ + 1.96 * se_)))
c26 = Wk[['spread_week', 'exports_kbd', 'cushing_mb']]
LL = []
for k_ in range(-4, 5):   # k > 0: physical variable k weeks after the spread
    LL.append(dict(lead_weeks=k_, exports=corr_ci(c26.spread_week, c26.exports_kbd.shift(-k_)),
                   cushing=corr_ci(c26.spread_week, c26.cushing_mb.shift(-k_))))
R['weekly_leadlag_2026'] = LL
dW = c26.diff()
R['weekly_diff_corr_2026'] = dict(cushing=corr_ci(dW.spread_week, dW.cushing_mb), exports=corr_ci(dW.spread_week, dW.exports_kbd),
                                  exports_lead2=corr_ci(dW.spread_week, dW.exports_kbd.shift(-2)))
pd.DataFrame([dict(lead_weeks=x['lead_weeks'], **{f'{v}_{k}': x[v][k] for v in ('exports', 'cushing') for k in ('r', 'n', 'lo', 'hi')}) for x in LL]).to_csv(
    os.path.join(O, 'table8_weekly_leadlag_2026.csv'), index=False, float_format='%.3f')
# crisis interaction in the long weekly model (crisis weeks: 6 Mar - 29 May 2026)
WL['crisis'] = ((WL.index >= '2026-03-06') & (WL.index <= CUT)).astype(float)
WL['dcush_l1_x'] = WL.dcush_l1 * WL.crisis; WL['dexp_l1_x'] = WL.dexp_l1 * WL.crisis
_cols = ['ds_l1', 'dcush_l1', 'dexp_l1', 'crisis', 'dcush_l1_x', 'dexp_l1_x']
_dd = WL[['ds'] + _cols].dropna()
_m = sm.OLS(_dd.ds, sm.add_constant(_dd[_cols])).fit(cov_type='HAC', cov_kwds={'maxlags': 4})
R['weekly_model_crisis'] = dict(n=int(_m.nobs), n_crisis=int(_dd.crisis.sum()), coef={c_: float(_m.params[c_]) for c_ in _cols},
                                t={c_: float(_m.tvalues[c_]) for c_ in _cols}, r2=float(_m.rsquared))
for k_, v_ in R['weekly_model'].items():
    pass
json.dump(R, open(os.path.join(O, 'results.json'), 'w'), indent=1, default=float, allow_nan=False)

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
fig, ax = plt.subplots(4, 1, figsize=(7.2, 9.0), sharex=True, gridspec_kw=dict(height_ratios=[1.3, 1, .9, .8]))
shade(ax[0]); ax[0].plot(seg.index, seg.brent, color=BLUE, lw=2, label='Brent (EIA RBRTE)')
ax[0].plot(seg.index, seg.wti, color=ORANGE, lw=2, ls='--', label='WTI Cushing (EIA RWTC)')
ax[0].set_ylabel('USD per barrel'); ax[0].legend(frameon=False, loc='upper left')
ax[0].set_title('(a) Spot prices', loc='left', fontsize=9, color=INK)
for code_, d_, dx in [('E1', '2026-03-02', 0), ('E2', '2026-03-11', 0), ('E3', '2026-03-18', -2.2), ('E3b', '2026-03-19', 2.8), ('E4', '2026-04-08', 0), ('E5', '2026-04-17', 0)]:
    ax[0].text(pd.Timestamp(d_) + pd.Timedelta(days=dx), ax[0].get_ylim()[1], code_, fontsize=6.5, color=INK2, ha='center', va='bottom')
shade(ax[1]); ax[1].axhline(0, color='#999999', lw=.8); ax[1].plot(seg.index, seg.spread, color=INK, lw=2)
for k, (a, z) in WIN.items():
    m = S.loc[a:z].mean(); ax[1].hlines(m, pd.Timestamp(a), pd.Timestamp(z), color=BLUE, lw=2)
    ax[1].text(pd.Timestamp(a), m + 1.0, f'mean {m:.2f}', fontsize=8, color=INK)
ax[1].set_ylabel('USD per barrel'); ax[1].set_title('(b) Same-date Brent–WTI spread and window means', loc='left', fontsize=9, color=INK)
rs = REL.loc['2026-01-02':CUT]
shade(ax[2]); ax[2].axhline(0, color='#999999', lw=.8); ax[2].plot(rs.index, rs, color=INK, lw=2)
for k, (a, z) in WIN.items():
    m = REL.loc[a:z].mean(); ax[2].hlines(m, pd.Timestamp(a), pd.Timestamp(z), color=BLUE, lw=2)
    ax[2].text(pd.Timestamp(a), m + 1.0, f'mean {m:.1f}%', fontsize=8, color=INK)
ax[2].set_ylabel('% of WTI price'); ax[2].set_title('(c) Relative spread, 100 × (Brent − WTI) / WTI, and window means', loc='left', fontsize=9, color=INK)
vs = vol_ds.loc['2026-01-02':CUT]
shade(ax[3]); ax[3].plot(vs.index, vs, color=INK, lw=2)
ax[3].set_ylabel('USD per barrel'); ax[3].set_title('(d) 20-observation rolling s.d. of daily spread changes (basis-risk proxy)', loc='left', fontsize=9, color=INK)
ax[3].xaxis.set_major_formatter(mdates.DateFormatter('%d %b')); ax[3].xaxis.set_major_locator(mdates.MonthLocator())
fig.tight_layout(); fig.savefig(os.path.join(O, 'fig1_prices_spread_vol.png'), dpi=300); plt.close(fig)

fig, ax = plt.subplots(2, 1, figsize=(7.2, 6.0), sharex=True)
rr = S.loc['2011-01-01':'2026-02-27'].rolling(n).mean()
rrel = REL.loc['2011-01-01':'2026-02-27'].rolling(n).mean()
for a_, ser_, tgt, unit, ttl in [(ax[0], rr, acute.mean(), 'USD per barrel', '(a) Dollar spread'),
                                 (ax[1], rrel, rel_acute, '% of WTI price', '(b) Relative spread')]:
    a_.plot(ser_.index, ser_, color=BLUE, lw=1.4, label=f'Rolling {n}-observation mean')
    a_.axhline(tgt, color=INK, lw=1.2, ls='--', label=f'2026 acute-window mean ({tgt:.2f})' if unit.startswith('USD') else f'2026 acute-window mean ({tgt:.1f}%)')
    for d_ in ('2015-12-18', '2023-06-01'): a_.axvline(pd.Timestamp(d_), color=INK2, lw=.8, ls=':')
    a_.set_ylabel(unit); a_.set_title(ttl, loc='left', fontsize=9, color=INK); a_.legend(frameon=False, loc='upper right', fontsize=8)
ax[0].text(pd.Timestamp('2016-02-01'), 22, 'U.S. export ban lifted\n(18 Dec 2015)', fontsize=7.5, color=INK2)
ax[0].text(pd.Timestamp('2023-07-01'), 16, 'WTI Midland in\nDated Brent\n(Jun 2023)', fontsize=7.5, color=INK2)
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
_rw = pd.Timestamp(R['exports_record']['week']); ax[1].annotate(f"record {R['exports_record']['value']:,.0f}", xy=(_rw, R['exports_record']['value']), xytext=(_rw + pd.Timedelta(days=9), R['exports_record']['value'] + 250), fontsize=7.5, color=INK, arrowprops=dict(arrowstyle='-', color=INK2, lw=.7))
ax[1].set_ylim(0, R['exports_record']['value'] * 1.18)
ax[2].plot(wk.index, wk.cushing_mb, color=ORANGE, lw=2, marker='o', ms=4, label='Cushing stocks (W_EPC0_SAX_YCUOK_MBBL)')
ax[2].set_ylabel('million barrels'); ax[2].set_title('(c) Cushing, OK crude stocks, level', loc='left', fontsize=9, color=INK)
ax[3].plot(wk.index, wk.spr_mb, color=AQUA, lw=2, marker='o', ms=4); ax[3].set_ylabel('million barrels')
ax[3].set_title('(d) Strategic Petroleum Reserve stocks, level (EIA WCSSTUS1)', loc='left', fontsize=9, color=INK)
_fd = pd.Timestamp(R['spr']['first_draw_week']); ax[3].axvline(_fd, color=INK2, lw=.8, ls=':'); ax[3].text(_fd + pd.Timedelta(days=2), wk.spr_mb.max() - 22, 'first large\nweekly draw', fontsize=7.5, color=INK2)
ax[3].xaxis.set_major_formatter(mdates.DateFormatter('%d %b')); ax[3].xaxis.set_major_locator(mdates.MonthLocator())
fig.tight_layout(); fig.savefig(os.path.join(O, 'fig3_physical.png'), dpi=300); plt.close(fig)
print('done')

# ---------------- Figure 4: benchmark cascade and export destinations ----------------
fig, ax = plt.subplots(2, 1, figsize=(7.2, 6.4))
cs_ = CAS.loc['2024-01-01':'2026-07-01']
ax[0].axhspan(R['cascade']['post2016_min'], R['cascade']['post2016_max'], color='#e6e6e6', lw=0, label='Brent − Dubai range, Jan 2016–Feb 2026')
ax[0].axhline(0, color='#999999', lw=.8)
ax[0].plot(cs_.index, cs_.brent_minus_dubai, color=ORANGE, lw=2, marker='o', ms=3.5, label='Brent − Dubai (IMF monthly)')
ax[0].plot(cs_.index, cs_.brent_minus_wti_eia, color=BLUE, lw=2, marker='o', ms=3.5, label='Brent − WTI (EIA, monthly mean of daily)')
ax[0].set_ylabel('USD per barrel'); ax[0].legend(frameon=False, loc='lower left', fontsize=8)
ax[0].set_title('(a) Monthly benchmark spreads, Jan 2024–Jul 2026', loc='left', fontsize=9, color=INK)
ax[0].xaxis.set_major_formatter(mdates.DateFormatter('%b\n%Y')); ax[0].xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 4, 7, 10]))
xr_ = XR.loc['2025-01-01':]
for col, colr, ls_ in [('Asia–Oceania', ORANGE, '-'), ('Europe', BLUE, '-'), ('Americas', AQUA, '-'), ('Other', INK2, ':')]:
    ax[1].plot(xr_.index, xr_[col], color=colr, lw=2, ls=ls_, marker='o', ms=3.5, label=col)
ax[1].axvspan(pd.Timestamp('2026-03-01'), pd.Timestamp('2026-05-31'), color=ORANGE, alpha=.08, lw=0)
ax[1].set_ylabel('thousand b/d'); ax[1].legend(frameon=False, loc='upper left', fontsize=8, ncol=4)
ax[1].set_title(f"(b) U.S. crude oil exports by destination region, Jan 2025–{pd.Timestamp(R['export_dest']['last_month']).strftime('%b %Y')}", loc='left', fontsize=9, color=INK)
ax[1].xaxis.set_major_formatter(mdates.DateFormatter('%b\n%Y')); ax[1].xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 4, 7, 10]))
fig.tight_layout(); fig.savefig(os.path.join(O, 'fig4_cascade_destinations.png'), dpi=300); plt.close(fig)
