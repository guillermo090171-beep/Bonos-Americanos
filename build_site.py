"""TreasuryMarket: rendimientos oficiales 5, 10 y 20 años e índices bursátiles."""
import csv
import datetime as dt
import io
import json
import pathlib
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
FILE = ROOT / 'datos.json'
TODAY = dt.datetime.now(dt.timezone.utc)
YEAR = TODAY.year

try:
    old = json.loads(FILE.read_text(encoding='utf-8'))
except (OSError, ValueError):
    old = {}

result = {
    'updated': TODAY.isoformat(),
    'treasury': old.get('treasury', {'date': None, '5': None, '10': None, '20': None}),
    'indices': old.get('indices', {}),
    'errors': [],
    'source_status': {}
}
result['treasury'].pop('15', None)
result['treasury'].setdefault('20', None)


def get(url, timeout=20):
    req = urllib.request.Request(url, headers={
        'User-Agent': 'Mozilla/5.0',
        'Accept': 'application/json,text/csv,*/*'
    })
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read().decode('utf-8-sig')


def treasury_json():
    url = 'https://home.treasury.gov/api/rates/daily_treasury_yield_curve/current.json'
    document = json.loads(get(url))
    row = document['current']
    day = dt.datetime.strptime(row['Date'], '%m/%d/%Y').date()
    return {
        'date': day.isoformat(),
        '5': float(row['5 Yr']),
        '10': float(row['10 Yr']),
        '20': float(row['20 Yr'])
    }


def treasury_csv():
    url = (
        'https://home.treasury.gov/resource-center/data-chart-center/'
        f'interest-rates/daily-treasury-rates.csv/{YEAR}/all'
        '?type=daily_treasury_yield_curve&_format=csv'
    )
    candidates = []
    for row in csv.DictReader(io.StringIO(get(url))):
        try:
            day = dt.datetime.strptime(row['Date'], '%m/%d/%Y').date()
            candidates.append((day, float(row['5 YR']), float(row['10 YR']), float(row['20 YR'])))
        except (KeyError, ValueError, TypeError):
            continue
    if not candidates:
        raise ValueError('CSV oficial sin observaciones válidas')
    day, five, ten, twenty = max(candidates)
    return {'date': day.isoformat(), '5': five, '10': ten, '20': twenty}


# Primero el servicio oficial JSON; si falla, CSV oficial.
treasury_errors = []
for source, function in [('JSON oficial', treasury_json), ('CSV oficial', treasury_csv)]:
    try:
        fresh = function()
        if dt.date.fromisoformat(fresh['date']) > TODAY.date():
            raise ValueError('La fuente contiene una fecha futura')
        result['treasury'] = fresh
        result['source_status']['treasury'] = 'actualizado desde ' + source
        break
    except Exception as exc:
        treasury_errors.append(source + ': ' + str(exc)[:120])
else:
    result['errors'].append('Tesoro: ' + ' | '.join(treasury_errors))
    result['source_status']['treasury'] = 'último dato válido conservado'

SYMBOLS = {
    'S&P 500': ('^GSPC', '^spx'),
    'Nasdaq Composite': ('^IXIC', '^ndq'),
    'Dow Jones': ('^DJI', '^dji'),
    'Russell 2000': ('^RUT', '^rut'),
    'IBEX 35': ('^IBEX', '^ibex'),
    'DAX': ('^GDAXI', '^dax'),
    'CAC 40': ('^FCHI', '^cac'),
    'FTSE 100': ('^FTSE', '^ukx'),
    'Euro Stoxx 50': ('^STOXX50E', '^sx5e'),
    'FTSE MIB': ('FTSEMIB.MI', '^ftmib'),
    'SMI': ('^SSMI', '^smi'),
    'AEX': ('^AEX', '^aex')
}
START = dt.datetime(YEAR - 1, 12, 15, tzinfo=dt.timezone.utc)


def compute(points):
    previous = [(day, value) for day, value in points if day.year == YEAR - 1 and value > 0]
    current = [(day, value) for day, value in points if day.year == YEAR and value > 0]
    if not previous or not current:
        raise ValueError('Histórico insuficiente para la rentabilidad anual')
    base_date, base = max(previous)
    date, close = max(current)
    return {
        'ytd': round((close / base - 1) * 100, 2),
        'date': date.isoformat(),
        'close': round(close, 2),
        'base_date': base_date.isoformat()
    }


def yahoo(symbol):
    path = urllib.parse.quote(symbol, safe='')
    url = (
        'https://query1.finance.yahoo.com/v8/finance/chart/' + path
        + f'?period1={int(START.timestamp())}'
        + f'&period2={int(TODAY.timestamp())}&interval=1d'
    )
    data = json.loads(get(url))['chart']['result'][0]
    closes = data['indicators']['quote'][0]['close']
    points = [
        (dt.datetime.fromtimestamp(timestamp, dt.timezone.utc).date(), float(value))
        for timestamp, value in zip(data['timestamp'], closes)
        if value is not None
    ]
    return compute(points)


def stooq(symbol):
    query = urllib.parse.urlencode({
        's': symbol,
        'd1': START.strftime('%Y%m%d'),
        'd2': TODAY.strftime('%Y%m%d'),
        'i': 'd'
    })
    rows = csv.DictReader(io.StringIO(get('https://stooq.com/q/d/l/?' + query)))
    points = [(dt.date.fromisoformat(row['Date']), float(row['Close'])) for row in rows]
    return compute(points)


for name, (yahoo_symbol, stooq_symbol) in SYMBOLS.items():
    failures = []
    for source, function, symbol in [
        ('Yahoo Finanzas', yahoo, yahoo_symbol),
        ('Stooq', stooq, stooq_symbol)
    ]:
        try:
            info = function(symbol)
            info.update({'source': source, 'symbol': symbol})
            result['indices'][name] = info
            result['source_status'][name] = 'actualizado desde ' + source
            break
        except Exception as exc:
            failures.append(source + ': ' + str(exc)[:75])
    else:
        result['errors'].append(name + ': ' + ' | '.join(failures))
        result['source_status'][name] = 'último dato válido conservado' if name in result['indices'] else 'sin datos'

FILE.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print('TREASURYMARKET')
print('Fecha bonos:', result['treasury'].get('date'))
for maturity in ('5', '10', '20'):
    print('Bono', maturity, 'años:', result['treasury'].get(maturity))
print('Fuente bonos:', result['source_status'].get('treasury'))
print('Índices bursátiles:', len(result['indices']))
print('Incidencias:', len(result['errors']))
for error in result['errors']:
    print('INCIDENCIA:', error)
