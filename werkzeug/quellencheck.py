"""Prüft nur, ob offene Datenquellen erreichbar sind. Speichert keine Rohdaten."""
import hashlib, io, re, time, zipfile
import requests
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (compatible; LLQuantLab research)"
F = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
H = "https://huggingface.co/datasets/OpenSourceAP/CrossSection/resolve/Data-Release-2026.10/"
U = {
 "french_ff3_m": F + "F-F_Research_Data_Factors_CSV.zip", "french_ff3_d": F + "F-F_Research_Data_Factors_daily_CSV.zip", "french_mom": F + "F-F_Momentum_Factor_CSV.zip",
 "french_ni": F + "Portfolios_Formed_on_NI_CSV.zip", "french_ind": F + "49_Industry_Portfolios_CSV.zip",
 "osap_ls": H + "Portfolios/Full%20Sets%20OP/PredictorLSretWide.parquet", "osap_doc": H + "SignalDoc.csv", "osap_dec": H + "Portfolios/Full%20Sets%20Alt/PredictorAltPorts_DecilesVW.parquet",
 "fred_unrate": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=UNRATE", "fred_dgs10": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10", "fred_vxapl": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=VXAPLCLS", "fred_cpi": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCSL",
 "cboe_vix": "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv", "cboe_put": "https://cdn.cboe.com/api/global/us_indices/daily_prices/PUT_History.csv", "cboe_pput": "https://cdn.cboe.com/api/global/us_indices/daily_prices/PPUT_History.csv",
 "binance_btc": "https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1d/BTCUSDT-1d-2026-11.zip", "binance_fund": "https://data.binance.vision/data/futures/um/monthly/fundingRate/BTCUSDT/BTCUSDT-fundingRate-2026-11.zip",
 "sec_fsds": "https://www.sec.gov/files/dera/data/financial-statement-data-sets/2024q1.zip", "shiller": "https://shillerdata.com/", "coinmetrics": "https://raw.githubusercontent.com/coinmetrics/data/master/csv/btc.csv",
}
for n, u in U.items():
    time.sleep(1)
    try:
        if n.startswith("sec"):
            import os
            r = S.get(u, timeout=120, headers={"User-Agent": "LL Quant Lab " + os.environ.get("SEC_KONTAKT", "").strip()})
        else:
            r = S.get(u, timeout=120)
        b = r.content; t = ""
        if r.ok and b[:2] == b"PK" and not n.startswith("osap"):
            z = zipfile.ZipFile(io.BytesIO(b)); t = str([(i.filename, i.file_size) for i in z.infolist()][:5]); x = z.read(z.namelist()[0])[:400000].decode("latin1").strip().splitlines(); t += " | " + " || ".join(x[:6])[:500] + " ... " + x[-1][:120]
        elif r.ok and b[:4] == b"PAR1":
            import pandas as pd
            d = pd.read_parquet(io.BytesIO(b)); t = f"{d.shape} {list(d.columns)[:8]} {d.iloc[0].tolist()[:4]} {d.iloc[-1].tolist()[:4]}"
        elif r.ok:
            x = b[:3_000_000].decode("latin1").strip().splitlines(); t = x[0][:300] + " | " + x[1][:200] + " ... " + x[-1][:200] if len(x) > 1 else x[0][:200]
            if n == "shiller": t = str(re.findall(r'[^"\']*ie_data\.xls[^"\']*', b.decode("latin1"))[:2])
        print(n, r.status_code, len(b), hashlib.sha256(b).hexdigest()[:8], t)
    except Exception as e:
        print(n, "FEHLER", type(e).__name__, str(e)[:200])
import yfinance as yf
for t in ["SPY", "^GSPC", "^PUT", "^BXM", "^PPUT", "^CLL", "^VIX", "^VIX3M", "QYLD", "XYLD", "RYLD", "JEPI", "JEPQ", "SSO", "UPRO", "SDS", "QLD", "TQQQ", "NVDL", "BJUL", "BUFR", "QQQ", "IWM", "^SP500TR", "VFINX", "VFITX", "VUSTX", "MDY", "IJR", "^IRX", "ES=F"]:
    try:
        d = yf.Ticker(t).history(start="1980-01-01", auto_adjust=False); print("YAHOO", t, len(d), str(d.index[0])[:10], str(d.index[-1])[:10], [round(float(x), 2) for x in d.iloc[-1][["Open", "High", "Low", "Close"]]], "Gleich-Open-Anteil", round(float((d["Open"] == d["Close"].shift()).mean()), 3))
    except Exception as e:
        print("YAHOO", t, "FEHLER", str(e)[:100])
