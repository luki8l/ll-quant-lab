"""Hilfslauf zu Nr. 43: strittige Fälle im Wortlaut."""
from __future__ import annotations

import json

from .kleinvorrang import LISTE
from .kleinvorrang_daten import laden, schnipsel

FAELLE = {("TEAM INC", "2001-05-09"), ("DOCUMENT SCIENCES CORP", "2001-02-16"), ("FASHIONMALL COM INC", "2001-07-02"), ("LTC PROPERTIES INC", "2001-09-10"), ("DELTA GALIL INDUSTRIES LTD", "2002-11-25"), ("OLD SECOND BANCORP INC", "2003-05-20"),
          ("UNITED COMMUNITY FINANCIAL CORP", "2004-01-28"), ("PRESSURE BIOSCIENCES INC", "2004-12-27"), ("AUTONATION INC /FL", "2006-03-10"), ("EMDEON CORP", "2006-10-20"), ("QLT INC/BC", "2008-12-05"), ("IMERGENT INC", "2010-11-03"), ("FBR & Co.", "2011-08-02"),
          ("GLEACHER & COMPANY, INC.", "2011-09-14"), ("WebMD Health Corp.", "2012-03-06"), ("AuRico Gold Inc.", "2012-12-18"), ("CHAMBERS STREET PROPERTIES", "2013-05-21"), ("HENNESSY ADVISORS INC", "2015-08-20"), ("GAIAM, INC", "2016-05-23"),
          ("SUNLINK HEALTH SYSTEMS INC", "2017-01-10"), ("SUNLINK HEALTH SYSTEMS INC", "2017-11-21"), ("Blue Bird Corp", "2018-09-14"), ("JMP GROUP LLC", "2019-05-16"), ("Command Center, Inc.", "2019-06-26"), ("Brookfield Property REIT Inc.", "2020-07-06"),
          ("NexPoint Strategic Opportunities Fund", "2020-10-30"), ("IMPERIAL OIL LTD", "2022-05-06"), ("IMPERIAL OIL LTD", "2022-11-04"), ("illumin Holdings Inc.", "2023-07-27"), ("IMPERIAL OIL LTD", "2023-11-03"), ("HIGHLAND OPPORTUNITIES & INCOME FUND", "2025-02-03")}
ENDE = r"accepted for (?:purchase|payment)|(?:has|have|had) accepted|(?:has|have|had|expects to) (?:re)?purchase|final results|preliminary results|terminated the|completed? (?:the|its)"




def rechnen() -> dict:
    from .kleinvorrang import handeln, kurse, pruefen, texte
    from . import werkzeug as w
    d = texte()
    k = kurse(d)
    d = pruefen(d, k)
    h = handeln(d, k, w.yahoo("SPY")["Close"])
    c = d[d["firma"].str.startswith(("CHAMBERS", "SUNLINK", "illumin", "SONOMA"))]
    return {"faelle": json.loads(h[h["sicher"] & (h["verpasst"] != "")][["firma", "tag", "verpasst", "netto", "ueber"]].to_json(orient="records", date_format="iso")), "zeilen": json.loads(c.to_json(orient="records", date_format="iso"))}
