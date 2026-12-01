"""Current public data snapshots, not point-in-time backtest inputs."""
import os,time,re
import requests
import pandas as pd

def get(url,params=None,sec=False):
    headers={}
    if sec:
        agent=os.environ.get('SEC_USER_AGENT','')
        if '@' not in agent: raise ValueError('Set SEC_USER_AGENT with contact email')
        headers={'User-Agent':agent}
        time.sleep(.25)
    r=requests.get(url,params=params,headers=headers,timeout=30); r.raise_for_status()
    return r.json()

def discover_sec():
    return list(get('https://www.sec.gov/files/company_tickers.json',sec=True).values())

def cik(value):
    if not str(value).isdigit() or len(str(value))>10: raise ValueError('Invalid CIK')
    return str(value).zfill(10)

def facts(company):
    return get(f'https://data.sec.gov/api/xbrl/companyfacts/CIK{cik(company)}.json',sec=True)

def annual_facts(data,asof):
    out={}
    tags={'revenue':'RevenueFromContractWithCustomerExcludingAssessedTax','net_income':'NetIncomeLoss','assets':'Assets','liabilities':'Liabilities','cash':'CashAndCashEquivalentsAtCarryingValue'}
    for key,tag in tags.items():
        rows=data.get('facts',{}).get('us-gaap',{}).get(tag,{}).get('units',{}).get('USD',[])
        rows=[x for x in rows if x.get('filed','9999')<asof and x.get('form') in ('10-K','10-K/A') and (key not in ('revenue','net_income') or ('start' in x and 330<=(pd.Timestamp(x['end'])-pd.Timestamp(x['start'])).days<=400))]
        if rows: out[key]=max(rows,key=lambda x:(x['end'],x['filed']))
    return out

def filings(company,forms=('4','4/A','13D','13G','SC 13D','SC 13G','13F-HR')):
    data=get(f'https://data.sec.gov/submissions/CIK{cik(company)}.json',sec=True)
    return pd.DataFrame(data['filings']['recent']).query('form in @forms').to_dict('records')

def cot(limit=100):
    if not 1<=limit<=1000: raise ValueError('Invalid limit')
    return get('https://publicreporting.cftc.gov/resource/6dca-aqww.json',{'$limit':limit,'$order':'report_date_as_yyyy_mm_dd DESC'})

def macro(country='USA',indicator='FP.CPI.TOTL.ZG'):
    if not re.fullmatch('[A-Z]{3}',country) or not re.fullmatch('[A-Z0-9.]+',indicator): raise ValueError('Invalid indicator')
    data=get(f'https://api.worldbank.org/v2/country/{country}/indicator/{indicator}',{'format':'json','per_page':100})
    return data[1]

def alpha(function,**params):
    key=os.environ.get('ALPHA_VANTAGE_API_KEY')
    if not key: raise ValueError('Set ALPHA_VANTAGE_API_KEY')
    d=get('https://www.alphavantage.co/query',dict(params,function=function,apikey=key))
    if any(k in d for k in ('Note','Information','Error Message')): raise RuntimeError('Provider unavailable or quota exceeded')
    return d

def insider(symbol): return alpha('INSIDER_TRANSACTIONS',symbol=symbol)
def institutional(symbol): return alpha('INSTITUTIONAL_HOLDINGS',symbol=symbol)
