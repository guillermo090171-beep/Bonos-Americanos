"""Actualiza las series disponibles sin sustituir datos válidos por valores inventados."""
import csv, datetime as dt, io, json, os, pathlib, time, urllib.error, urllib.parse, urllib.request
ROOT=pathlib.Path(__file__).resolve().parent
TODAY=dt.datetime.now(dt.timezone.utc)
YEAR=TODAY.year
FILE=ROOT/'datos.json'
try: old=json.loads(FILE.read_text(encoding='utf-8'))
except (OSError,ValueError): old={}
result={'updated':TODAY.isoformat(),'treasury':old.get('treasury',{'date':None,'5':None,'10':None,'15':None}),'indices':old.get('indices',{}),'errors':[],'source_status':{}}

def get(url,timeout=18):
    req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; TreasuryMarket/1.1; public market research)','Accept':'application/json,text/csv,*/*'})
    with urllib.request.urlopen(req,timeout=timeout) as response:return response.read().decode('utf-8-sig')

def treasury():
    url=f'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{YEAR}/all?type=daily_treasury_yield_curve&_format=csv'
    rows=list(csv.DictReader(io.StringIO(get(url))))
    candidates=[]
    for row in rows:
        try:
            day=dt.datetime.strptime(row['Date'],'%m/%d/%Y').date()
            candidates.append((day,float(row['5 YR']),float(row['10 YR'])))
        except (KeyError,ValueError,TypeError):continue
    if not candidates:raise ValueError('CSV oficial sin observaciones válidas')
    day,five,ten=max(candidates)
    result['treasury']={'date':day.isoformat(),'5':five,'10':ten,'15':None}
    result['source_status']['treasury']='actualizado'

# La segunda fuente es Stooq: su disponibilidad y sus símbolos varían según el índice.
SYMBOLS={
'S&P 500':('^GSPC','^spx'),'Nasdaq Composite':('^IXIC','^ndq'),
'Dow Jones':('^DJI','^dji'),'Russell 2000':('^RUT','^rut'),
'IBEX 35':('^IBEX','^ibex'),'DAX':('^GDAXI','^dax'),
'CAC 40':('^FCHI','^cac'),'FTSE 100':('^FTSE','^ukx'),
'Euro Stoxx 50':('^STOXX50E','^sx5e'),'FTSE MIB':('FTSEMIB.MI','^ftmib'),
'SMI':('^SSMI','^smi'),'AEX':('^AEX','^aex')}
START=dt.datetime(YEAR-1,12,15,tzinfo=dt.timezone.utc)

def compute(points):
    # Base = último cierre del año anterior; final = último cierre del año actual.
    prev=[(d,v) for d,v in points if d.year==YEAR-1 and v>0]
    curr=[(d,v) for d,v in points if d.year==YEAR and v>0]
    if not prev or not curr:raise ValueError('histórico insuficiente para calcular la variación anual')
    base=max(prev)[1];date,close=max(curr)
    return {'ytd':round((close/base-1)*100,2),'date':date.isoformat(),'close':round(close,2),'base_date':max(prev)[0].isoformat()}

def yahoo(symbol):
    path=urllib.parse.quote(symbol,safe='')
    url=f'https://query1.finance.yahoo.com/v8/finance/chart/{path}?period1={int(START.timestamp())}&period2={int(TODAY.timestamp())}&interval=1d'
    doc=json.loads(get(url));data=doc['chart']['result'][0]
    closes=data['indicators']['quote'][0]['close']
    points=[(dt.datetime.fromtimestamp(t,dt.timezone.utc).date(),float(v)) for t,v in zip(data['timestamp'],closes) if v is not None]
    return compute(points)

def stooq(symbol):
    query=urllib.parse.urlencode({'s':symbol,'d1':START.strftime('%Y%m%d'),'d2':TODAY.strftime('%Y%m%d'),'i':'d'})
    rows=list(csv.DictReader(io.StringIO(get('https://stooq.com/q/d/l/?'+query))))
    points=[(dt.date.fromisoformat(r['Date']),float(r['Close'])) for r in rows]
    return compute(points)

try:treasury()
except Exception as e:
    result['errors'].append('Tesoro: '+str(e)[:130]);result['source_status']['treasury']='último dato válido conservado' if result['treasury'].get('date') else 'sin datos'

for name,(y,s) in SYMBOLS.items():
    errors=[]
    for source,func,symbol in [('Yahoo Finanzas',yahoo,y),('Stooq',stooq,s)]:
        try:
            info=func(symbol);info.update({'source':source,'symbol':symbol});result['indices'][name]=info
            result['source_status'][name]='actualizado desde '+source
            break
        except Exception as e:errors.append(f'{source}: {str(e)[:75]}')
    else:
        result['errors'].append(name+': '+' | '.join(errors))
        result['source_status'][name]='último dato válido conservado' if name in result['indices'] else 'sin datos'

FILE.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print('Bonos:',result['treasury']['date'],'Índices:',len(result['indices']),'Incidencias:',len(result['errors']))
# La tarea no falla por una fuente puntual: conserva datos válidos, indica fechas y reintenta en una hora.
