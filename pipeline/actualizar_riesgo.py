"""Actualiza el riesgo climático con pronósticos de Open-Meteo (https://open-meteo.com, CC BY 4.0).
Lee data/grilla.json, consulta el pronóstico de 3 días y escribe data/riesgo_actual.json
y una fila en data/historico.csv. Si algo falla, NO toca los datos anteriores."""
import csv, json, os, sys, time, urllib.request
from datetime import datetime, timezone

DATOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
LOTE = 100
UMBRAL_LLUVIA_MM = 20   # referencial; mantener alineado con index.html
UMBRAL_HELADA_C = 0


def consultar(lote):
    url = ("https://api.open-meteo.com/v1/forecast?latitude=" + ",".join(str(p[1]) for p in lote)
           + "&longitude=" + ",".join(str(p[0]) for p in lote)
           + "&daily=precipitation_sum,temperature_2m_min&forecast_days=3&timezone=America%2FLima")
    for intento in range(3):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                d = json.load(r)
            return d if isinstance(d, list) else [d]
        except Exception as e:
            print("Intento", intento + 1, "falló:", e, file=sys.stderr)
            time.sleep(5 * (intento + 1))
    raise SystemExit("No se pudo consultar Open-Meteo. Se conservan los datos anteriores.")


def main():
    with open(os.path.join(DATOS, "grilla.json"), encoding="utf-8") as f:
        grilla = json.load(f)
    puntos = []
    for i in range(0, len(grilla), LOTE):
        lote = grilla[i:i + LOTE]
        resp = consultar(lote)
        if len(resp) != len(lote):
            raise SystemExit("Respuesta incompleta. Se conservan los datos anteriores.")
        for (lo, la), o in zip(lote, resp):
            dia = o["daily"]
            temps = [v for v in dia["temperature_2m_min"] if v is not None]
            if not temps:
                continue
            lluvia = max((v or 0) for v in dia["precipitation_sum"])
            puntos.append({"lo": lo, "la": la, "el": round(o.get("elevation") or 0),
                           "p": round(lluvia, 1), "t": round(min(temps), 1)})
        time.sleep(1)
    if len(puntos) < 0.9 * len(grilla):
        raise SystemExit("Faltan demasiados puntos. Se conservan los datos anteriores.")

    ahora = datetime.now(timezone.utc).replace(microsecond=0)
    salida = {"generado": ahora.isoformat().replace("+00:00", "Z"),
              "fuente": "Open-Meteo.com (CC BY 4.0)", "horizonte_horas": 72, "puntos": puntos}
    tmp = os.path.join(DATOS, "riesgo_actual.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(salida, f, separators=(",", ":"))
    os.replace(tmp, os.path.join(DATOS, "riesgo_actual.json"))

    with open(os.path.join(DATOS, "historico.csv"), "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([
            salida["generado"], len(puntos),
            sum(1 for p in puntos if p["p"] >= UMBRAL_LLUVIA_MM),
            sum(1 for p in puntos if p["t"] <= UMBRAL_HELADA_C),
            max(p["p"] for p in puntos), min(p["t"] for p in puntos)])
    print("Actualizado:", salida["generado"], "-", len(puntos), "puntos")


if __name__ == "__main__":
    main()
