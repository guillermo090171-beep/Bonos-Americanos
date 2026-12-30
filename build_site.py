"""
TreasuryMarket
Actualización automática de bonos estadounidenses y bolsas mundiales.

Bonos: 5, 10 y 20 años.
Bolsas: 12 índices estadounidenses y europeos.

Los datos se obtienen de fuentes externas.
Si una fuente falla, se conservan los últimos datos válidos.
"""

import csv
import datetime as dt
import io
import json
import pathlib
import urllib.parse
import urllib.request


# ============================================================
# CONFIGURACIÓN GENERAL
# ============================================================

ROOT = pathlib.Path(__file__).resolve().parent
FILE = ROOT / "datos.json"

TODAY = dt.datetime.now(dt.timezone.utc)
YEAR = TODAY.year


# ============================================================
# RECUPERAR DATOS ANTERIORES
# ============================================================

try:
    old = json.loads(FILE.read_text(encoding="utf-8"))
except (OSError, ValueError):
    old = {}


result = {
    "updated": TODAY.isoformat(),
    "treasury": old.get(
        "treasury",
        {
            "date": None,
            "5": None,
            "10": None,
            "20": None
        }
    ),
    "indices": old.get("indices", {}),
    "errors": [],
    "source_status": {}
}

# Eliminar la antigua referencia de 15 años
result["treasury"].pop("15", None)

# Garantizar que existe el campo de 20 años
result["treasury"].setdefault("20", None)


# ============================================================
# FUNCIÓN PARA CONSULTAR FUENTES EXTERNAS
# ============================================================

def get(url, timeout=18):

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json,text/csv,*/*"
        }
    )

    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read().decode("utf-8-sig")


# ============================================================
# BONOS DEL TESORO ESTADOUNIDENSE
# 5, 10 Y 20 AÑOS
# ============================================================

def treasury():

    url = (
        "https://home.treasury.gov/resource-center/"
        "data-chart-center/interest-rates/"
        f"daily-treasury-rates.csv/{YEAR}/all"
        "?type=daily_treasury_yield_curve&_format=csv"
    )

    content = get(url)

    rows = list(csv.DictReader(io.StringIO(content)))

    candidates = []

    for row in rows:

        try:

            day = dt.datetime.strptime(
                row["Date"], "%m/%d/%Y"
            ).date()

            five = float(row["5 YR"])
            ten = float(row["10 YR"])
            twenty = float(row["20 YR"])

            candidates.append(
                (day, five, ten, twenty)
            )

        except (KeyError, ValueError, TypeError):
            continue

    if not candidates:
        raise ValueError(
            "No hay observaciones válidas del Tesoro"
        )

    day, five, ten, twenty = max(candidates)

    result["treasury"] = {
        "date": day.isoformat(),
        "5": five,
        "10": ten,
        "20": twenty
    }

    result["source_status"]["treasury"] = "actualizado"


# ============================================================
# ÍNDICES BURSÁTILES
# ============================================================

SYMBOLS = {

    "S&P 500": ("^GSPC", "^spx"),

    "Nasdaq Composite": ("^IXIC", "^ndq"),

    "Dow Jones": ("^DJI", "^dji"),

    "Russell 2000": ("^RUT", "^rut"),

    "IBEX 35": ("^IBEX", "^ibex"),

    "DAX": ("^GDAXI", "^dax"),

    "CAC 40": ("^FCHI", "^cac"),

    "FTSE 100": ("^FTSE", "^ukx"),

    "Euro Stoxx 50": ("^STOXX50E", "^sx5e"),

    "FTSE MIB": ("FTSEMIB.MI", "^ftmib"),

    "SMI": ("^SSMI", "^smi"),

    "AEX": ("^AEX", "^aex")

}


# ============================================================
# FECHA INICIAL PARA CALCULAR RENTABILIDAD ANUAL
# ============================================================

START = dt.datetime(
    YEAR - 1,
    12,
    15,
    tzinfo=dt.timezone.utc
)


# ============================================================
# CALCULAR RENTABILIDAD BURSÁTIL
# ============================================================

def compute(points):

    # Último cierre del año anterior
    prev = [
        (d, v)
        for d, v in points
        if d.year == YEAR - 1 and v > 0
    ]

    # Cierres del año actual
    curr = [
        (d, v)
        for d, v in points
        if d.year == YEAR and v > 0
    ]

    if not prev or not curr:
        raise ValueError(
            "Histórico insuficiente para calcular rentabilidad"
        )

    base_date, base = max(prev)

    date, close = max(curr)

    # Rentabilidad desde el cierre del año anterior
    ytd = (close / base - 1) * 100

    return {
        "ytd": round(ytd, 2),
        "date": date.isoformat(),
        "close": round(close, 2),
        "base_date": base_date.isoformat()
    }


# ============================================================
# CONSULTAR YAHOO FINANZAS
# ============================================================

def yahoo(symbol):

    path = urllib.parse.quote(symbol, safe="")

    url = (
        "https://query1.finance.yahoo.com/v8/finance/chart/"
        f"{path}"
        f"?period1={int(START.timestamp())}"
        f"&period2={int(TODAY.timestamp())}"
        "&interval=1d"
    )

    doc = json.loads(get(url))

    data = doc["chart"]["result"][0]

    closes = data["indicators"]["quote"][0]["close"]

    points = []

    for timestamp, value in zip(
        data["timestamp"],
        closes
    ):

        if value is None:
            continue

        day = dt.datetime.fromtimestamp(
            timestamp,
            dt.timezone.utc
        ).date()

        points.append((day, float(value)))

    return compute(points)


# ============================================================
# CONSULTAR STOOQ COMO FUENTE ALTERNATIVA
# ============================================================

def stooq(symbol):

    query = urllib.parse.urlencode({
        "s": symbol,
        "d1": START.strftime("%Y%m%d"),
        "d2": TODAY.strftime("%Y%m%d"),
        "i": "d"
    })

    url = "https://stooq.com/q/d/l/?" + query

    rows = list(
        csv.DictReader(
            io.StringIO(get(url))
        )
    )

    points = []

    for row in rows:

        day = dt.date.fromisoformat(row["Date"])

        close = float(row["Close"])

        points.append((day, close))

    return compute(points)


# ============================================================
# ACTUALIZAR BONOS
# ============================================================

try:

    treasury()

except Exception as e:

    result["errors"].append(
        "Tesoro: " + str(e)[:130]
    )

    if result["treasury"].get("date"):

        result["source_status"]["treasury"] = (
            "último dato válido conservado"
        )

    else:

        result["source_status"]["treasury"] = "sin datos"


# ============================================================
# ACTUALIZAR LAS 12 BOLSAS
# ============================================================

for name, (y, s) in SYMBOLS.items():

    errors = []

    sources = [
        ("Yahoo Finanzas", yahoo, y),
        ("Stooq", stooq, s)
    ]

    for source, func, symbol in sources:

        try:

            info = func(symbol)

            info.update({
                "source": source,
                "symbol": symbol
            })

            result["indices"][name] = info

            result["source_status"][name] = (
                "actualizado desde " + source
            )

            break

        except Exception as e:

            errors.append(
                f"{source}: {str(e)[:75]}"
            )

    else:

        result["errors"].append(
            name + ": " + " | ".join(errors)
        )

        if name in result["indices"]:

            result["source_status"][name] = (
                "último dato válido conservado"
            )

        else:

            result["source_status"][name] = "sin datos"


# ============================================================
# GUARDAR RESULTADOS
# ============================================================

FILE.write_text(
    json.dumps(
        result,
        ensure_ascii=False,
        indent=2
    ),
    encoding="utf-8"
)


# ============================================================
# MOSTRAR RESUMEN DE EJECUCIÓN
# ============================================================

print("===================================")
print("TREASURYMARKET")
print("===================================")

print(
    "Fecha bonos:",
    result["treasury"].get("date")
)

print(
    "Bono 5 años:",
    result["treasury"].get("5")
)

print(
    "Bono 10 años:",
    result["treasury"].get("10")
)

print(
    "Bono 20 años:",
    result["treasury"].get("20")
)

print(
    "Índices bursátiles:",
    len(result["indices"])
)

print(
    "Incidencias:",
    len(result["errors"])
)

print("===================================")
