"""Nur eine Datenprobe, keine Rechnung: Gibt es die Binance-Dateien von GitHub aus, und welche Coins?"""
import io
import re
import zipfile

import requests

S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"


def ordner(prefix: str) -> list[str]:
    aus, marker = [], ""
    while True:
        t = requests.get(S3, params={"delimiter": "/", "prefix": prefix, "marker": marker}, timeout=60).text
        p = re.findall(r"<Prefix>([^<]+)</Prefix>", t)[1:]
        k = re.findall(r"<Key>([^<]+)</Key>", t)
        aus += p + k
        if "<IsTruncated>true" not in t:
            return aus
        marker = re.findall(r"<NextMarker>([^<]+)</NextMarker>", t)[0] if "<NextMarker>" in t else (p + k)[-1]


def rechnen() -> dict:
    f = [x.split("/")[-2] for x in ordner("data/futures/um/monthly/fundingRate/")]
    s = [x.split("/")[-2] for x in ordner("data/spot/monthly/klines/")]
    k = [x.split("/")[-2] for x in ordner("data/futures/um/monthly/klines/")]
    usdt = [x for x in f if re.fullmatch(r"[A-Z0-9]+USDT", x)]
    print("Funding", len(f), "davon USDT", len(usdt), "Spot", len(s), "Perp-Kurse", len(k), "mit Spot", len(set(usdt) & set(s)), flush=True)
    print("Beispiele tot:", [x for x in ("LUNAUSDT", "FTTUSDT", "SRMUSDT", "ANCUSDT", "BTCSTUSDT") if x in usdt], "ohne Spot:", sorted(set(usdt) - set(s))[:60])
    for sym in ("BTCUSDT", "LUNAUSDT", "FTTUSDT"):
        z = [x for x in ordner(f"data/futures/um/monthly/fundingRate/{sym}/") if x.endswith(".zip")]
        print(sym, len(z), z[0], z[-1])
    for pfad in ("futures/um/monthly/fundingRate/BTCUSDT/BTCUSDT-fundingRate-2024-03.zip", "futures/um/monthly/klines/BTCUSDT/1d/BTCUSDT-1d-2024-03.zip", "spot/monthly/klines/BTCUSDT/1d/BTCUSDT-1d-2024-03.zip", "spot/monthly/klines/BTCUSDT/1d/BTCUSDT-1d-2026-11.zip", "futures/um/monthly/fundingRate/BTCUSDT/BTCUSDT-fundingRate-2020-01.zip"):
        r = requests.get(f"https://data.binance.vision/data/{pfad}", timeout=60)
        print(pfad, r.status_code, zipfile.ZipFile(io.BytesIO(r.content)).read(zipfile.ZipFile(io.BytesIO(r.content)).namelist()[0]).decode().splitlines()[:3] if r.ok else "")
    return {"start": "probe"}
