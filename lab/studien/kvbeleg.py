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


NOCH = ("LTC PROP", "DELTA GALIL", "AUTONATION", "IMERGENT", "AuRico", "HENNESSY", "GAIAM", "Brookfield Property REIT", "TEAM INC", "SUNLINK", "PRESSURE", "QLT", "FBR", "GLEACHER")


def rechnen() -> dict:
    from .kleinvorrang_text import lesen
    aus = []
    for x in json.loads(LISTE.read_text()):
        if (x["firma"], x["tag"]) in FAELLE and x["firma"].startswith(NOCH):
            t = laden(x["pfad"])
            na = [(tag, laden(p, 1_000_000)) for tag, p in x["nachtraege"]]
            aus.append({"firma": x["firma"], "tag": x["tag"], "pfad": x["pfad"], "gelesen": lesen(t, na, x["tag"]), "symbol": schnipsel(t, r"symbols?", 80, 60, 3), "kurs": schnipsel(t, r"last (?:reported|full)", 80, 260, 3),
                        "preis": schnipsel(t[:120000], r"\$ ?\d+\.\d\d", 100, 60, 4), "nach": [[tag, len(u), schnipsel(u[:400000], r"\$ ?\d+\.\d\d|expired|oversubscribed|were tendered|terminat", 160, 260, 5)] for tag, u in na[-2:]]})
    return {"faelle": aus}
