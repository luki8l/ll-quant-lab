"""Hilfslauf: Welche Kurse gibt es? Zeigt nur Zeiträume, keine Renditen. Wird vor main entfernt."""
from __future__ import annotations

import re
import time
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from . import werkzeug as w

MUNI = """NEA NAD NVG NZF NMZ NUV NUW NIM NXP NXQ NXR NXC NXN NAC NCA NKX NAN NRK NNY NQP NPV NXJ NOM NMT NUO NMS NAZ NMY NTX NMCO NDMO NMI NEV NID NIQ NUM NVX NKG NMZ NPI NPM NQM NQU NQS NQI NMA NMO NPP NPF NPG NPT NIO NIF NXZ NZH NEV NVC NVJ NRB NBJ
MUI MUE MUA MYD MYI MQY MQT MVF MVT MFL MHD MEN MUJ MYJ MUC MCA MYN MUS MPA MIY MHN MHE MFT MNE MZA BFK BLE BTT BKN BYM BTA BBK BAF BFZ BFO BNY BNJ BSE BSD BPS BHV BZM BJZ BPK BKK BMT BMN BFY
EIM EVN ENX EVM EOT ETX EIV EVY EVJ EVO EVP EMI IIM VKQ VGM VMO VKI VPV VTN VCV OIA VTJ VMV VIM VOQ IQI IQT IMT IQM IMS ICS IIC IQC IQN
PMF PML PMX PCQ PCK PZC PNF PNI PYN KTF KSM LEO DSM DMF DMB DCF PMM PMO PMG PMN MFM CMU CXE CXH MMU MHF MNP SBI MTT MAV MHI AFB FMN FPT NBH NBW NBO MMD VMM VFL VCF RMM RMI RFM MZF MGB BIE BAF MUH MVT PIA CEV EVK SBG MHF""".split()
REST = """ADX PEO GAM TY CET SOR RVT RMT GAB GGT GUT GDV GRX BDJ BOE BGY BGR BME BST BUI BCX CII EOS EOI ETV ETW ETY ETG ETO ETJ ETB EXG EVT EVG EVF EFR EFT EVV ERC ERH EAD PTY PCN PCM PHK PFL PFN PGP RCS PDI PDO DSL DLY DBL HYT HIX HIO HYI EHI EMD EDD EDF EDI TEI GIM FAX FCO AOD AGD IGD IGA IDE IAE IHD JPC JPS JPI JFR JRO JSD JQC JRI JRS JGH JLS BTZ BIT BHK BKT BGT BGX BSL BGB FRA DSU VVR VLT VTA VBF PHD HPI HPF HPS PDT HTD HTY BTO GDL GNT CHI CHY CSQ CHW CHN CCD CGO AVK NCV NCZ NFJ NIE ACV FCT FFC FLC PFD PFO DFP LDP PSF RQI RNP RFI UTF FOF INB MCR MIN MMT MGF CIF MFV MCN MSD CAF TDF IFN IIF TWN TWF TF TTF THW THQ HQH HQL SWZ GF EEA JEQ CEE MXF MXE GCH LDF AWF ACP ARDC NHF OXLC ECC KIO ISD GHY MPV MCI TSI WIA WIW WEA GDO DHF DHY KYN EMO CTR NTG TYG TPZ SRV FEN FIF FMO FPL FEI SZC DIAX SPXX BXMX QQQX JCE JTA JTD UTG DNP DPG DSE LGI LOR ZTR NBB GBAB BBN ASA ASG USA SPE NRO JOF KF SGF APB MSF RIT IRL ITF GUT FTF LEO INSI PAI BHY""".split()
MASS = "VWLTX VWITX MUB VWEHX SPY AGG HYG VBMFX".split()
LAND = """^GSPC ^GDAXI ^FCHI ^FTSE ^IBEX FTSEMIB.MI ^AEX ^BFX PSI20.LS ^SSMI ^ATX ^OMXC20 ^OMXC25 ^OMX ^OMXS30 OSEBX.OL OBX.OL ^OSEAX WIG20.WA ^WIG20 FPXAA.PR ^PX XU100.IS GD.AT ^ATG IMOEX.ME RTSI.ME ^N225 ^KS11 ^AXJO ^AORD ^J203.JO ^JN0U.JO ^TASI.SR ^MERV ^BVSP ^MXX ^IPSA ^SPIPSA ^COLCAP ICOL ^SPBLPGPT ^IBVC ^GSPTSE ^CASE30 ^TA125.TA ^MASI ^ISEQ ^OMXH25 ^BUX.BD ^BET.RO ^CRBEX SOFIX.SO ^HSI ^STI ^NZ50 ^GNRI.QA ^ECU
EWG EWQ EWU EWP EWI EWN EWK EWL EWO EDEN EWD NORW EPOL TUR GREK RSX EWJ EWY EWA EZA KSA ARGT EWZ EWW ECH EPU EWC EGPT EIS PGAL EIRL EFNL ENZL QAT ACWI URTH""".split()


def kurse(t: str) -> pd.DataFrame | None:
    """Schluss, Schluss mit Ausschüttungen und Stückzahl von Yahoo. None, wenn es nichts gibt."""
    p = w.ORT / f"cef_{re.sub('[^A-Za-z0-9-]', '_', t)}.csv"
    if not w.frisch(p, 5):
        import yfinance as yf

        for warten in (0, 3):
            time.sleep(warten)
            try:
                d = yf.Ticker(t).history(start="1985-01-01", auto_adjust=False)
            except Exception as e:  # noqa: BLE001
                print(t, str(e)[:80], flush=True)
                continue
            if len(d):
                break
        else:
            return None
        d.index = pd.DatetimeIndex(d.index.tz_localize(None)).normalize()
        d = d[~d.index.duplicated(keep="last")][["Close", "Adj Close", "Volume"]].dropna(subset=["Close"])
        d = d[d.index < pd.Timestamp.now("UTC").tz_localize(None).normalize()]
        if not len(d):
            return None
        p.parent.mkdir(parents=True, exist_ok=True)
        d.rename_axis("Date").to_csv(p)
    return pd.read_csv(p, parse_dates=["Date"], index_col="Date")


def zeit(t: str):
    d = kurse(t)
    return t, None if d is None else [str(d.index[0].date()), str(d.index[-1].date()), len(d)]


def rechnen() -> dict:
    alle = list(dict.fromkeys(MUNI + REST))
    lade = lambda l: dict(ThreadPoolExecutor(8).map(zeit, list(dict.fromkeys(l))))
    p = {"kurs": lade(alle), "mass": lade(MASS), "land": lade(LAND)}
    p["nav"] = lade([f"X{t}X" for t in alle if p["kurs"][t]])
    print({k: (sum(v is not None for v in x.values()), len(x)) for k, x in p.items()}, flush=True)
    return {"urteil": "kippt", **p}
