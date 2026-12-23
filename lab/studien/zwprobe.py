"""Hilfslauf zu den Zwillingsaktien: Welche Paare liefert Yahoo, wie lang, wie liquide, wie sauber? Rechnet keine Strategie."""
from __future__ import annotations

import time

import numpy as np
import pandas as pd

LISTE = """
CH: RO.SW ROG.SW|LISN.SW LISP.SW|SCHN.SW SCHP.SW|UHR.SW UHRN.SW
DE: VOW.DE VOW3.DE|BMW.DE BMW3.DE|HEN.DE HEN3.DE|SIX2.DE SIX3.DE|FPE.DE FPE3.DE|SRT.DE SRT3.DE|DRW8.DE DRW3.DE|RWE.DE RWE3.DE|KSB.DE KSB3.DE|MEO.DE MEO3.DE|CEC.DE CEC1.DE|BIO.DE BIO3.DE|EUK2.DE EUK3.DE
SE: ATCO-A.ST ATCO-B.ST|VOLV-A.ST VOLV-B.ST|ERIC-A.ST ERIC-B.ST|INVE-A.ST INVE-B.ST|SEB-A.ST SEB-C.ST|SHB-A.ST SHB-B.ST|ESSITY-A.ST ESSITY-B.ST|SCA-A.ST SCA-B.ST|EPI-A.ST EPI-B.ST|SKF-A.ST SKF-B.ST|ELUX-A.ST ELUX-B.ST|INDU-A.ST INDU-C.ST|HUSQ-A.ST HUSQ-B.ST|SSAB-A.ST SSAB-B.ST|STE-A.ST STE-R.ST|KINV-A.ST KINV-B.ST|TEL2-A.ST TEL2-B.ST|MTG-A.ST MTG-B.ST|HOLM-A.ST HOLM-B.ST|RATO-A.ST RATO-B.ST|SWEC-A.ST SWEC-B.ST|NCC-A.ST NCC-B.ST|CORE-A.ST CORE-B.ST|SAGA-A.ST SAGA-B.ST|HUFV-A.ST HUFV-C.ST|VPLAY-A.ST VPLAY-B.ST|SVOL-A.ST SVOL-B.ST|MIDW-A.ST MIDW-B.ST|SKIS-A.ST SKIS-B.ST|ORTI-A.ST ORTI-B.ST|EPRO-A.ST EPRO-B.ST|NMAN-A.ST NMAN-B.ST
DK: MAERSK-A.CO MAERSK-B.CO|CARL-A.CO CARL-B.CO|ROCK-A.CO ROCK-B.CO
NO: SCHA.OL SCHB.OL|VENDA.OL VENDB.OL|WWI.OL WWIB.OL|ODF.OL ODFB.OL
FI: STEAV.HE STERV.HE|METSA.HE METSB.HE|KESKOA.HE KESKOB.HE|ORNAV.HE ORNBV.HE|ALBAV.HE ALBBV.HE|RAIKV.HE RAIVV.HE|ILKKA1.HE ILKKA2.HE
IT: TIT.MI TITR.MI|DAN.MI DANR.MI|BZU.MI BZUR.MI|ISP.MI ISPR.MI|SPM.MI SPMR.MI
ES: GRF.MC GRF-P.MC
UK: SDR.L SDRC.L|YNGA.L YNGN.L|RDSA.L RDSB.L
US: GOOG GOOGL|BRK-A BRK-B|FOXA FOX|NWSA NWS|LEN LEN-B|HEI HEI-A|BF-A BF-B|UAA UA|LBRDA LBRDK|LBTYA LBTYK|FWONA FWONK|LILA LILAK|MOG-A MOG-B|HVT HVT-A|GTN GTN-A|CWEN CWEN-A|RUSHA RUSHB|CENT CENTA|BIO BIO-B|MKC MKC-V|WLY WLYB|GEF GEF-B|CRD-A CRD-B|TAP TAP-A|UHAL UHAL-B|LGF-A LGF-B|ZG Z|BELFA BELFB|AGM AGM-A|BH BH-A|KELYA KELYB|SENEA SENEB|BATRA BATRK|QRTEA QRTEB|DGICA DGICB|WSO WSO-B|STZ STZ-B|DISCA DISCK|VIAC VIACA|PARA PARAA|LSXMA LSXMK|HUBB HUBA|CMCSA CMCSK|NYCB NYT|PBR PBR-A|BBD BBDO|EBR EBR-B|AKO-A AKO-B|CIG CIG-C|RDI RDIB|MOV MOV|ARTNA ARTNB|GLIBA GLIBK|LLYVA LLYVK|SATS SATS
CA: TECK-A.TO TECK-B.TO|RCI-A.TO RCI-B.TO|CTC.TO CTC-A.TO|BBD-A.TO BBD-B.TO|QBR-A.TO QBR-B.TO|TCL-A.TO TCL-B.TO|CCL-A.TO CCL-B.TO|ACO-X.TO ACO-Y.TO|CU.TO CU-X.TO|CSW-A.TO CSW-B.TO|DII-A.TO DII-B.TO|CCA.TO CCA.TO|SJR-A.TO SJR-B.TO
BR: PETR3.SA PETR4.SA|ITUB3.SA ITUB4.SA|BBDC3.SA BBDC4.SA|ELET3.SA ELET6.SA|AXIA3.SA AXIA6.SA|CMIG3.SA CMIG4.SA|GGBR3.SA GGBR4.SA|GOAU3.SA GOAU4.SA|USIM3.SA USIM5.SA|ITSA3.SA ITSA4.SA|SANB3.SA SANB4.SA|CPLE3.SA CPLE6.SA|BRAP3.SA BRAP4.SA|TAEE3.SA TAEE4.SA|KLBN3.SA KLBN4.SA|ALUP3.SA ALUP4.SA|SAPR3.SA SAPR4.SA|BRKM3.SA BRKM5.SA|POMO3.SA POMO4.SA|LAME3.SA LAME4.SA|VALE3.SA VALE5.SA|BPAC3.SA BPAC5.SA|ISAE3.SA ISAE4.SA|UNIP3.SA UNIP6.SA|CSMG3.SA CSMG3.SA|OIBR3.SA OIBR4.SA
KR: 005930.KS 005935.KS|005380.KS 005385.KS|005380.KS 005387.KS|051910.KS 051915.KS|066570.KS 066575.KS|051900.KS 051905.KS|090430.KS 090435.KS|003550.KS 003555.KS|006400.KS 006405.KS|009150.KS 009155.KS|000810.KS 000815.KS|034730.KS 03473K.KS|000880.KS 000885.KS|071050.KS 071055.KS|005940.KS 005945.KS|006800.KS 006805.KS|097950.KS 097955.KS|001040.KS 001045.KS|003490.KS 003495.KS|096770.KS 096775.KS|010950.KS 010955.KS|078930.KS 078935.KS|002790.KS 002795.KS|000150.KS 000155.KS
"""


def paare() -> list[tuple[str, str, str]]:
    aus = []
    for z in LISTE.strip().splitlines():
        land, rest = z.split(": ", 1)
        aus += [(land, *p.split()) for p in rest.split("|") if len(set(p.split())) == 2]
    return aus


def laden(t: str) -> pd.DataFrame | None:
    import yfinance as yf
    for warten in (0, 6):
        time.sleep(warten)
        try:
            d = yf.Ticker(t).history(start="1990-01-01", auto_adjust=False)
        except Exception as e:  # noqa: BLE001
            print(t, str(e)[:80])
            continue
        if len(d):
            d.index = pd.DatetimeIndex(d.index.tz_localize(None)).normalize()
            return d[~d.index.duplicated(keep="last")]
    return None


def rechnen() -> dict:
    aus = []
    for land, a, b in paare():
        x, y = laden(a), laden(b)
        if x is None or y is None:
            aus.append({"land": land, "a": a, "b": b, "fehlt": [t for t, d in ((a, x), (b, y)) if d is None]})
            continue
        i = x.index.intersection(y.index)
        if len(i) < 60:
            aus.append({"land": land, "a": a, "b": b, "fehlt": ["zu kurz"]})
            continue
        x, y = x.loc[i], y.loc[i]
        q = np.log(x["Close"] / y["Close"])
        s = q.diff().abs()
        u = pd.concat([(x["Close"] * x["Volume"]).rolling(60).median(), (y["Close"] * y["Volume"]).rolling(60).median()], axis=1).min(axis=1)
        null = ((x["Volume"] == 0) | (y["Volume"] == 0))
        sprung = s[s > .08]
        zurueck = [str(t.date()) for t in sprung.index if i.get_loc(t) + 5 < len(i) and i.get_loc(t) > 0 and abs(q.iloc[i.get_loc(t) + 1:i.get_loc(t) + 6].median() - q.iloc[i.get_loc(t) - 1]) < .3 * abs(q.loc[t] - q.iloc[i.get_loc(t) - 1])]
        z = lambda r: {"umsatz": None if r not in u.index.year else float(u[u.index.year == r].median()), "null": float(null[null.index.year == r].mean())}
        aus.append({"land": land, "a": a, "b": b, "von": str(i[0].date()), "bis": str(i[-1].date()), "tage": len(i), "verhaeltnis": float(np.exp(q.median())), "schwankung_q": float(q.std()),
                    "jahre": {str(r): z(r) for r in (2003, 2008, 2012, 2016, 2020, 2024, 2026) if (i.year == r).any()}, "spruenge": len(sprung), "zurueck": zurueck[:12], "bleiben": [str(t.date()) for t in sprung.index if str(t.date()) not in zurueck][:12]})
    return {"paare": aus}
