"""TreasuryMarket: fichas oficiales de emisiones, sin confundir subasta con mercado."""
import datetime as dt
import json
import pathlib
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
OUTPUT = ROOT / 'bonos_emisiones.json'
API = 'https://www.treasurydirect.gov/TA_WS/securities/auctioned'
TERMS = {'2': '2-Year', '5': '5-Year', '10': '10-Year', '20': '20-Year', '30': '30-Year'}


def request_data(days=240):
    query = urllib.parse.urlencode({'format': 'json', 'days': days})
    req = urllib.request.Request(API + '?' + query, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=45) as response:
        data = json.load(response)
    if not isinstance(data, list):
        raise ValueError('Formato inesperado del servicio de subastas')
    return data


def date(value):
    return str(value or '')[:10]


def number(value):
    try:
        return float(value) if str(value).strip() else None
    except (ValueError, TypeError):
        return None


def main():
    today = dt.datetime.now(dt.timezone.utc).date()
    rows = request_data()
    selected = {}
    for maturity, term in TERMS.items():
        matches = []
        for row in rows:
            if str(row.get('securityTerm', '')).strip().lower() != term.lower():
                continue
            if row.get('securityType') not in ('Note', 'Bond'):
                continue
            if str(row.get('inflationProtected', '')).lower() == 'yes' or str(row.get('floatingRate', '')).lower() == 'yes':
                continue
            if date(row.get('auctionDate') or row.get('competitiveAuctionCloseDate')) > today.isoformat():
                continue
            if not row.get('cusip') or not row.get('maturityDate'):
                continue
            matches.append(row)
        matches.sort(key=lambda r: (date(r.get('auctionDate') or r.get('competitiveAuctionCloseDate')), date(r.get('issueDate'))), reverse=True)
        row = matches[0] if matches else None
        selected[maturity] = ({
            'cusip': row.get('cusip'),
            'term': term,
            'coupon_percent': number(row.get('interestRate')),
            'maturity_date': date(row.get('maturityDate')),
            'issue_date': date(row.get('issueDate')),
            'auction_date': date(row.get('auctionDate') or row.get('competitiveAuctionCloseDate')),
            'auction_price_per_100': number(row.get('highPrice')),
            'auction_yield_percent': number(row.get('highYield')),
            'secondary_price_per_100': None,
            'secondary_ytm_percent': None,
            'secondary_price_status': 'Pendiente de fuente de mercado secundario',
        } if row else {'term': term, 'status': 'Sin emisión verificada en la consulta'})
    if not any('cusip' in value for value in selected.values()):
        raise RuntimeError('La API no devolvió emisiones verificables; no se reemplaza el archivo anterior')
    payload = {
        'updated': dt.datetime.now(dt.timezone.utc).isoformat(),
        'source': 'TreasuryDirect TA_WS - auctioned securities',
        'warning': 'Los precios de subasta NO son precios actuales de negociación. Las YTM del mercado secundario no están disponibles.',
        'securities': selected,
    }
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    for term, item in selected.items():
        print(term, 'años:', item.get('cusip', item.get('status')))


if __name__ == '__main__':
    main()
