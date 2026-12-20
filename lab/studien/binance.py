"""Offenes Archiv von Binance (data.binance.vision): Dateilisten, Laden, Lesen. Gemeinsam für die Krypto-Studien, rechnet selbst nichts."""
from __future__ import annotations

import io
import re
import time
import zipfile

import numpy as np
import pandas as pd

S3, DATEI = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision", "https://data.binance.vision/"
FIAT = set("USDC BUSD TUSD USDP PAX FDUSD DAI SUSD UST USTC USDE USD1 XUSD BFUSD RLUSD USDS AEUR EURI EUR GBP AUD TRY BRL RUB UAH NGN ZAR JPY U".split())


def hole(url: str, **kw):
    import requests

    for warten in (0, 2, 8, 30):
        time.sleep(warten)
        try:
            r = requests.get(url, timeout=90, **kw)
            if r.ok or r.status_code == 404:
                return r
        except requests.RequestException:
            pass
    raise RuntimeError(f"nicht geladen: {url}")


def liste(prefix: str, ordner: bool) -> list[str]:
    aus, marker = [], ""
    while True:
        t = hole(S3, params={"prefix": prefix, "marker": marker, **({"delimiter": "/"} if ordner else {})}).text
        z = re.findall(r"<Prefix>([^<]+)</Prefix>", t)[1:] if ordner else [k for k in re.findall(r"<Key>([^<]+)</Key>", t) if k.endswith(".zip")]
        aus += z
        if "<IsTruncated>true" not in t:
            return aus
        marker = (re.findall(r"<NextMarker>([^<]+)</NextMarker>", t) or re.findall(r"<Key>([^<]+)</Key>", t)[-1:])[0]


def spotname(perp: str, spot: set[str]) -> str | None:
    """Passendes Spot-Paar: 1000SHIBUSDT gehört zu SHIBUSDT."""
    if not re.fullmatch(r"[A-Z0-9]+USDT", perp) or perp[:-4] in FIAT:
        return None
    if perp in spot:
        return perp
    m = re.fullmatch(r"(1000000|10000|1000|1M)([A-Z0-9]+USDT)", perp)
    return m.group(2) if m and m.group(2) in spot and m.group(2)[:-4] not in FIAT else None


def zeit(ms: pd.Series) -> pd.DatetimeIndex:
    """Zeitpunkt in UTC aus Milli- oder Mikrosekunden."""
    x = ms.astype("int64")
    return pd.DatetimeIndex(pd.to_datetime(np.where(x > 10**14, x // 1000, x), unit="ms"))


def krypto_perps() -> list[str]:
    """Alle Perps gegen USDT mit Spot-Paar, auch die toten, ohne Stablecoins und Währungen."""
    spot = {x.split("/")[-2] for x in liste("data/spot/monthly/klines/", True)}
    return [p for x in liste("data/futures/um/monthly/fundingRate/", True) if spotname(p := x.split("/")[-2], spot)]


def zip_csv(b: bytes) -> list[list[str]]:
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        return [x.split(",") for x in z.read(z.namelist()[0]).decode().splitlines() if x[:1].isdigit()]
