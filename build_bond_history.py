"""
TreasuryMarket
Historico de rendimientos del Tesoro estadounidense.
Vencimientos: 2, 5, 10, 20 y 30 anos.
"""

import csv
import datetime as dt
import io
import json
import pathlib
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
OUTPUT = ROOT / "historico_bonos.json"

MATURITIES = {
    "2": "2 YR",
    "5": "5 YR",
    "10": "10 YR",
    "20": "20 YR",
    "30": "30 YR"
}

TODAY = dt.datetime.now(dt.timezone.utc).date()


def download_csv(year):

    url = (
        "https://home.treasury.gov/resource-center/data-chart-center/"
        f"interest-rates/daily-treasury-rates.csv/{year}/all"
        "?type=daily_treasury_yield_curve&_format=csv"
    )

    print("DESCARGANDO:", url, flush=True)

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0",
            "Accept": "text/csv,*/*"
        }
    )

    with urllib.request.urlopen(request, timeout=40) as response:
        content = response.read().decode("utf-8-sig")

    print("PRIMEROS CARACTERES:", repr(content[:250]), flush=True)

    reader = csv.DictReader(io.StringIO(content))

    print("COLUMNAS:", reader.fieldnames, flush=True)

    rows = list(reader)

    print("FILAS:", len(rows), flush=True)

    if rows:
        print("PRIMERA FILA:", rows[0], flush=True)

    return rows


def load_previous():

    try:
        return json.loads(
            OUTPUT.read_text(encoding="utf-8")
        )
    except (OSError, ValueError):
        return {}


def run():

    previous = load_previous()

    points = {}

    for maturity in MATURITIES:

        points[maturity] = {}

        old_series = previous.get(
            "series", {}
        ).get(maturity, [])

        for item in old_series:

            if not isinstance(item, dict):
                continue

            date = item.get("date")
            value = item.get("yield")

            if isinstance(date, str) and isinstance(value, (int, float)):
                points[maturity][date] = value

    errors = []

    for year in range(TODAY.year - 5, TODAY.year + 1):

        print("\nPROCESANDO ANO:", year, flush=True)

        try:

            rows = download_csv(year)

            for row in rows:

                try:

                    date_text = row.get("Date")

                    if not date_text:
                        continue

                    date = dt.datetime.strptime(
                        date_text.strip(),
                        "%m/%d/%Y"
                    ).date()

                    if date > TODAY:
                        continue

                    for maturity, column in MATURITIES.items():

                        raw_value = row.get(column)

                        if raw_value is None:
                            continue

                        raw_value = raw_value.strip()

                        if not raw_value:
                            continue

                        value = float(raw_value)

                        if 0 <= value <= 30:

                            points[maturity][
                                date.isoformat()
                            ] = value

                except (ValueError, TypeError, AttributeError):
                    continue

        except Exception as exc:

            message = (
                f"{year}: "
                f"{type(exc).__name__}: {exc}"
            )

            errors.append(message)

            print(
                "ERROR DESCARGANDO:",
                message,
                flush=True
            )

    cutoff = TODAY - dt.timedelta(days=1830)

    series = {}

    for maturity in MATURITIES:

        series[maturity] = []

        for date, value in sorted(
            points[maturity].items()
        ):

            if date >= cutoff.isoformat():

                series[maturity].append({
                    "date": date,
                    "yield": value
                })

    latest = {}

    for maturity, observations in series.items():

        last = (
            observations[-1]
            if observations else None
        )

        previous_day = (
            observations[-2]
            if len(observations) > 1 else None
        )

        change = None

        if last and previous_day:

            change = round(
                (
                    last["yield"]
                    - previous_day["yield"]
                ) * 100,
                1
            )

        latest[maturity] = {
            "date": last["date"] if last else None,
            "ytm_reference": last["yield"] if last else None,
            "change_bp": change
        }

    print("\nRESULTADO FINAL", flush=True)

    for maturity in MATURITIES:

        print(
            maturity,
            "ANOS:",
            len(series[maturity]),
            "OBSERVACIONES",
            flush=True
        )

    if not any(series.values()):

        print(
            "NO SE HAN ENCONTRADO DATOS VALIDOS",
            flush=True
        )

        print(
            "ERRORES:",
            errors,
            flush=True
        )

        raise RuntimeError(
            "No hay datos historicos disponibles"
        )

    result = {
        "updated": dt.datetime.now(
            dt.timezone.utc
        ).isoformat(),

        "source": (
            "U.S. Treasury Daily Treasury "
            "Par Yield Curve"
        ),

        "description": (
            "Rendimientos oficiales de referencia. "
            "No representan precios de bonos individuales."
        ),

        "latest": latest,

        "series": series,

        "errors": errors
    }

    OUTPUT.write_text(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print(
        "\nHISTORICO GUARDADO CORRECTAMENTE",
        flush=True
    )


if __name__ == "__main__":
    run()
