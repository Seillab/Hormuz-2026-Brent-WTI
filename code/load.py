import pandas as pd, numpy as np
D='/home/claude/bw/data/'
def eia(f, sheet='Data 1'):
    x=pd.read_excel(D+f, sheet_name=sheet, skiprows=2)
    x.columns=['date','value']; x['date']=pd.to_datetime(x['date']); return x.dropna().set_index('date')['value']
def fred(s):
    x=pd.read_csv(D+f'fred_{s}.csv',parse_dates=['observation_date'])
    x.columns=['date','value']; x['value']=pd.to_numeric(x['value'],errors='coerce'); return x.dropna().set_index('date')['value']
if __name__=='__main__':
    b,w,h=eia('RBRTEd.xls'),eia('RWTCd.xls'),eia('RNGWHHDd.xls')
    for n,s in [('Brent',b),('WTI',w),('HH',h)]: print(n,s.index.min().date(),s.index.max().date(),len(s))
    # cross-check vs FRED
    for n,e,f in [('Brent',b,fred('DCOILBRENTEU')),('WTI',w,fred('DCOILWTICO')),('HH',h,fred('DHHNGSP'))]:
        j=pd.concat([e,f],axis=1,join='inner').loc['2025':'2026-05-31']; d=(j.iloc[:,0]-j.iloc[:,1]).abs()
        print(n,'common obs',len(j),'max abs diff',d.max(), 'EIA-only dates',len(e.loc['2025':'2026-05-31'].index.difference(f.index)),'FRED-only',len(f.loc['2025':'2026-05-31'].index.difference(e.index)))
    print(pd.concat({'Brent':b,'WTI':w,'HH':h},axis=1).loc['2026-02-20':'2026-03-25'])
