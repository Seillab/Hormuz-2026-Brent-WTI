"""Brent–WTI benchmark divergence during the 2026 Strait of Hormuz disruption.
Reproduces every number, table and figure in the manuscript from EIA files in ../data.
Run:  python3 -I code/run_all.py   (outputs to ../outputs)
"""
import json, os, warnings
import numpy as np, pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
warnings.filterwarnings('ignore')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'data'); O = os.path.join(ROOT, 'outputs'); os.makedirs(O, exist_ok=True)

def eia(f):
    x = pd.read_excel(os.path.join(D, f), sheet_name='Data 1', skiprows=2)
    x.columns = ['date', 'v']; x['date'] = pd.to_datetime(x['date'])
    return x.dropna().set_index('date')['v'].astype(float)

# ---------------- data ----------------
brent, wti, hh = eia('RBRTEd.xls'), eia('RWTCd.xls'), eia('RNGWHHDd.xls')
ex, cush, stk, spr, prod = (eia(f) for f in ['WCREXUS2w.xls', 'W_EPC0_SAX_YCUOK_MBBLw.xls',
                                             'WCESTUS1w.xls', 'WCSSTUS1w.xls', 'WCRFPUS2w.xls'])
CUT = '2026-05-31'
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
add('Acute ending 31 Mar', S.loc['2026-02-28':'2026-03-31'], bm)
add('Acute ending 8 Apr (U.S.–Iran ceasefire)', S.loc['2026-02-28':'2026-04-08'], bm)
add('Acute ending 30 Apr', S.loc['2026-02-28':'2026-04-30'], bm)
add('Follow-up, 16 Apr–29 May (main)', fol, bm)
add('Follow-up after 17 Apr reopening statement', S.loc['2026-04-17':CUT], bm)
add('Follow-up, May only', S.loc['2026-05-01':CUT], bm)
T3 = pd.DataFrame(rob); T3.to_csv(os.path.join(O, 'table3_robustness.csv'), index=False, float_format='%.2f')
R['robustness'] = T3.to_dict('records')
R['acute_days_above_base_max'] = int((acute > base.max()).sum()); R['base_max'] = base.max()
R['follow_last'] = (str(S.index[-1].date()), float(S.iloc[-1]))
R['acute_max'] = (str(acute.idxmax().date()), float(acute.max()))

# ---------------- Table 4: historical benchmark ----------------
n = int(acute.count()); hist = S.loc[:'2026-02-27']; roll = hist.rolling(n).mean().dropna()
hb = []
for lab, start in [('All common history (from 1987)', None), ('Since Jan 2011', '2011-01-01'),
                   ('Since Jan 2016 (post export-ban era)', '2016-01-01')]:
    r = roll if start is None else roll.loc[start:]
    nov = r.iloc[::n]
    hb.append(dict(sample=lab, window_len=n, first_window_end=str(r.index.min().date()), n_windows=int(len(r)),
                   share_windows_ge_acute=float((r >= acute.mean()).mean()), max_window_mean=float(r.max()),
                   max_window_end=str(r.idxmax().date()), n_nonoverlap=int(len(nov)), nonoverlap_ge=int((nov >= acute.mean()).sum())))
T4 = pd.DataFrame(hb); T4.to_csv(os.path.join(O, 'table4_history.csv'), index=False, float_format='%.3f')
R['history'] = T4.to_dict('records')
r16 = roll.loc['2016-01-01':]; R['post2016_p99'] = float(r16.quantile(.99)); R['post2016_max'] = float(r16.max())

# ---------------- Table 5: event repricing ----------------
r = 100 * np.log(P[['brent', 'wti']]).diff(); dS = S.diff()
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
    ev.append(row)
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
Wk = pd.concat({'exports_kbd': ex, 'cushing_mb': cush / 1000, 'commercial_mb': stk / 1000, 'spr_mb': spr / 1000,
                'production_kbd': prod}, axis=1, sort=True).loc['2026-01-02':'2026-05-29']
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
R['exports_record'] = dict(value=float(ex.max()), week=str(ex.idxmax().date()), prev_record=float(ex.loc[:'2025'].max()),
                           prev_record_week=str(ex.loc[:'2025'].idxmax().date()))
R['cushing'] = dict(feb27=float(cush.loc['2026-02-27'] / 1000), peak=float(cush.loc['2026-03':'2026-05'].max() / 1000),
                    peak_week=str(cush.loc['2026-03':'2026-05'].idxmax().date()), may29=float(cush.loc['2026-05-29'] / 1000))
R['spr'] = dict(feb27=float(spr.loc['2026-02-27'] / 1000), may29=float(spr.loc['2026-05-29'] / 1000),
                first_draw_week=str(spr.loc['2026-03':].diff().lt(-100).idxmax().date()))
# lead-lag correlation (descriptive): weekly spread vs exports in following week
c = Wk[['spread_week', 'exports_kbd', 'cushing_mb']].copy()
R['corr_spread_exports_next'] = float(c.spread_week.corr(c.exports_kbd.shift(-2)))
R['corr_spread_exports_same'] = float(c.spread_week.corr(c.exports_kbd))
R['corr_spread_cushing'] = float(c.spread_week.corr(c.cushing_mb))
R['hh_jan_peak'] = (str(hh.loc['2026-01'].idxmax().date()), float(hh.loc['2026-01'].max()))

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
vv = vol.loc['2026-01-02':CUT]
shade(ax[2]); ax[2].plot(vv.index, vv.brent, color=BLUE, lw=2, label='Brent'); ax[2].plot(vv.index, vv.wti, color=ORANGE, lw=2, ls='--', label='WTI')
ax[2].set_ylabel('% per day'); ax[2].legend(frameon=False, loc='upper left')
ax[2].set_title('(c) 20-observation rolling s.d. of daily log returns', loc='left', fontsize=9, color=INK)
ax[2].xaxis.set_major_formatter(mdates.DateFormatter('%d %b')); ax[2].xaxis.set_major_locator(mdates.MonthLocator())
fig.text(0.01, 0.005, 'Grey: baseline (2–27 Feb). Shaded: acute window (2 Mar–15 Apr). Dotted lines: E1–E5 event anchors.', fontsize=7.5, color=INK2)
fig.tight_layout(rect=(0, 0.02, 1, 1)); fig.savefig(os.path.join(O, 'fig1_prices_spread_vol.png'), dpi=300); plt.close(fig)

fig, ax = plt.subplots(figsize=(7.2, 3.4))
rr = roll.loc['2011-01-01':]
ax.plot(rr.index, rr, color=BLUE, lw=1.4, label=f'Rolling {n}-observation mean spread')
ax.axhline(acute.mean(), color=INK, lw=1.2, ls='--', label=f'2026 acute-window mean ({acute.mean():.2f})')
ax.axvline(pd.Timestamp('2015-12-18'), color=INK2, lw=.8, ls=':'); ax.text(pd.Timestamp('2016-02-01'), 24, 'U.S. export ban lifted\n(18 Dec 2015)', fontsize=7.5, color=INK2)
ax.set_ylabel('USD per barrel'); ax.legend(frameon=False, loc='upper right', fontsize=8)
fig.tight_layout(); fig.savefig(os.path.join(O, 'fig2_history.png'), dpi=300); plt.close(fig)

wk = Wk.loc['2026-01-02':'2026-05-29']
fig, ax = plt.subplots(3, 1, figsize=(7.2, 6.4), sharex=True)
for a in ax:
    a.axvspan(pd.Timestamp('2026-02-28'), pd.Timestamp('2026-04-15'), color='#f8dccd', lw=0, alpha=.55)
ax[0].plot(wk.index, wk.spread_week, color=INK, lw=2, marker='o', ms=4); ax[0].set_ylabel('USD/bbl')
ax[0].set_title('(a) Weekly mean Brent–WTI spread', loc='left', fontsize=9, color=INK)
ax[1].bar(wk.index, wk.exports_kbd, width=5, color=BLUE); ax[1].set_ylabel('thousand b/d')
ax[1].axhline(R['exports_record']['prev_record'], color=INK2, lw=.8, ls='--'); ax[1].text(wk.index[0], R['exports_record']['prev_record'] + 120, 'pre-2026 weekly record', fontsize=7.5, color=INK2)
ax[1].set_title('(b) U.S. crude oil exports (EIA WCREXUS2)', loc='left', fontsize=9, color=INK)
ax[2].plot(wk.index, wk.cushing_mb, color=ORANGE, lw=2, marker='o', ms=4, label='Cushing stocks (W_EPC0_SAX_YCUOK_MBBL)')
ax[2].set_ylabel('million barrels'); ax[2].set_title('(c) Cushing, OK crude stocks', loc='left', fontsize=9, color=INK)
ax[2].xaxis.set_major_formatter(mdates.DateFormatter('%d %b')); ax[2].xaxis.set_major_locator(mdates.MonthLocator())
fig.tight_layout(); fig.savefig(os.path.join(O, 'fig3_physical.png'), dpi=300); plt.close(fig)
print('done')
