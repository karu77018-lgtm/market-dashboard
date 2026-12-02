"""USD/JPY daily rate -> fx_usdjpy.csv (date, rate) in the current (data) folder.  Local only.
Yahoo JPY=X first (close of the day), FRED DEXJPUS (noon New York) as the fallback.  No key needed."""
import io, sys
import pandas as pd

def from_yahoo():
    import yfinance as yf
    d = yf.download('JPY=X', start='2014-06-01', progress=False, auto_adjust=False)
    s = d['Close'].squeeze().dropna()
    s.index = pd.to_datetime(s.index).tz_localize(None).normalize()
    return s

def from_fred():
    import requests
    r = requests.get('https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXJPUS', timeout=60)
    d = pd.read_csv(io.StringIO(r.text), parse_dates=[0], index_col=0)
    s = pd.to_numeric(d.iloc[:, 0], errors='coerce').dropna()
    return s['2014-06-01':]

for name, fn in (('yahoo JPY=X', from_yahoo), ('FRED DEXJPUS', from_fred)):
    try:
        s = fn()
        if len(s) > 2000:
            s.rename_axis('date').rename('rate').to_csv('fx_usdjpy.csv')
            print('fx_usdjpy.csv from', name, len(s), 'rows', s.index[0].date(), '->', s.index[-1].date(), 'last', round(float(s.iloc[-1]), 2))
            sys.exit(0)
        print(name, 'too short', len(s))
    except Exception as e:
        print(name, 'failed:', type(e).__name__, str(e)[:120])
print('no FX data: realized.py will run in USD only')
