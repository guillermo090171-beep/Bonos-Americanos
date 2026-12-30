"""TreasuryMarket: datos de la curva oficial de EE. UU. y evolución histórica."""
import csv
import datetime as dt
import io
import json
import pathlib
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / 'historico_bonos.json'
MATURITIES = {'2': '2 YR', '5': '5 YR', '10': '10 YR', '20': '20 YR', '30': '30 YR'}
TODAY = dt.datetime.now(dt.timezone.utc).date()


def get_csv(year):
    url = (f'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/'
           f'daily-treasury-rates.csv/{year}/all?type=daily_treasury_yield_curve&_format=csv')
    request = urllib.request.Request(url, headers={'User-Agent': 'TreasuryMarket/1.0'})
    with urllib.request.urlopen(request, timeout=35) as response:
        return list(csv.DictReader(io.StringIO(response.read().decode('utf-8-sig'))))


def run():
    try:
        previous = json.loads(OUT.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        previous = {}
    points = {key: {item['date']: item['yield'] for item in previous.get('series', {}).get(key, [])
                    if isinstance(item, dict) and isinstance(item.get('date'), str)
                    and isinstance(item.get('yield'), (int, float))}
              for key in MATURITIES}
    errors = []
    # Relee cinco años completos y el año actual; si falla una fuente conserva los históricos.
    for year in range(TODAY.year - 5, TODAY.year + 1):
        try:
            rows = get_csv(year)
            if not rows:
                raise ValueError('CSV sin filas')
            for row in rows:
                try:
                    date = dt.datetime.strptime(row['Date'].strip(), '%m/%d/%Y').date()
                except (KeyError, ValueError, AttributeError):
                    continue
                if date > TODAY:
                    continue
                for key, column in MATURITIES.items():
                    try:
                        value = float(row[column])
                        if 0 <= value <= 30:
                            points[key][date.isoformat()] = value
                    except (KeyError, TypeError, ValueError):
                        pass
        except Exception as exc:
            errors.append(f'{year}: {type(exc).__name__}: {str(exc)[:100]}')
    series = {key: [{'date': date, 'yield': value} for date, value in sorted(points[key].items())
                    if date >= (TODAY - dt.timedelta(days=1830)).isoformat()]
              for key in MATURITIES}
    latest = {}
    for key, observations in series.items():
        last = observations[-1] if observations else None
        prior = observations[-2] if len(observations) > 1 else None
        latest[key] = {'date': last['date'] if last else None,
                       'ytm_reference': last['yield'] if last else None,
                       'change_bp': round((last['yield'] - prior['yield']) * 100, 1)
                       if last and prior else None}
    if not any(series.values()):
                print("ERRORES DE DESCARGA:", errors, flush=True)
        raise RuntimeError('No hay datos oficiales ni histórico conservado')
    output = {'updated': dt.datetime.now(dt.timezone.utc).isoformat(),
              'description': 'Rendimientos par de referencia del Tesoro, no precios ni YTM de emisiones individuales',
              'source': 'U.S. Treasury daily treasury par yield curve',
              'latest': latest, 'series': series, 'errors': errors}
    OUT.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Histórico de bonos actualizado:', {k: len(v) for k, v in series.items()})
    if errors:
        print('Avisos:', errors)


if __name__ == '__main__':
    run()
