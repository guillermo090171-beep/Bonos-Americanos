"""TreasuryMarket: histórico de rendimientos del Tesoro estadounidense."""

import csv
import datetime as dt
import io
import json
import pathlib
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / "historico_bonos.json"

MATURITIES = {
    "2": "2 YR",
    "5": "5 YR",
    "10": "10 YR",
    "20": "20 YR",
    "30": "30 YR",
}

TODAY = dt.datetime.now(dt.timezone.utc).date()


def get_csv(year):
    url = (
        "https://home.treasury.gov/resource-center/data-chart-center/"
        f"interest-rates/daily-treasury-rates.csv/{year}/all"
        "?type=daily_treasury_yield_curve&_format=csv"
    )

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0"}
    )

    with urllib.request.urlopen(request, timeout=35) as response:
        content = response.read().decode("utf-8-sig")

    return list(csv.DictReader(io.StringIO(content)))


def run():
    try:
        previous = json.loads(OUT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        previous = {}

    points = {}

    for key in MATURITIES:
        points[key] = {}

        for item in previous.get("series", {}).get(key, []):
            if isinstance(item, dict):
                date = item.get("date")
                value = item.get("yield")

                if isinstance(date, str) and isinstance(value, (int, float)):
                    points[key][date] = value

    errors = []

    for year in range(TODAY.year - 5, TODAY.year + 1):
        print(f"Descargando datos del Tesoro: {year}", flush=True)

        try:
            rows = get_csv(year)

            if not rows:
                raise ValueError("CSV sin filas")

            for row in rows:
                try:
                    date = dt.datetime.strptime(
                        row["Date"].strip(), "%m/%d/%Y"
                    ).date()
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
                        continue

        except Exception as exc:
            message = f"{year}: {type(exc).__name__}: {exc}"
            errors.append(message)
            print("ERROR DE DESCARGA:", message, flush=True)

    cutoff = TODAY - dt.timedelta(days=1830)

    series = {}

    for key in MATURITIES:
        series[key] = []

        for date, value in sorted(points[key].items()):
            if date >= cutoff.isoformat():
                series[key].append({
                    "date": date,
                    "yield": value
                })

    latest = {}

    for key, observations in series.items():
        last = observations[-1] if observations else None
        prior = observations[-2] if len(observations) > 1 else None

        latest[key] = {
            "date": last["date"] if last else None,
            "ytm_reference": last["yield"] if last else None,
            "change_bp": (
                round((last["yield"] - prior["yield"]) * 100, 1)
                if last and prior else None
            )
        }

    if not any(series.values()):
        print("ERRORES DE DESCARGA:", errors, flush=True)
        raise RuntimeError(
            "No hay datos oficiales ni histórico conservado"
        )

    output = {
        "updated": dt.datetime.now(dt.timezone.utc).isoformat(),
        "description": (
            "Rendimientos oficiales de referencia del Tesoro. "
            "No son precios ni YTM de emisiones individuales."
        ),
        "source": "U.S. Treasury daily treasury par yield curve",
        "latest": latest,
        "series": series,
        "errors": errors
    }

    OUT.write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("HISTÓRICO DE BONOS ACTUALIZADO", flush=True)

    for key, observations in series.items():
        print(
            f"Bono {key} años: {len(observations)} observaciones",
            flush=True
        )


if __name__ == "__main__":
    run()
