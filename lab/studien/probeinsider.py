"""Nur eine Datenprobe, keine Rendite: Insider-Daten der SEC (Formulare 3, 4, 5)."""
import io
import time
import zipfile

import pandas as pd
import requests

from lab.studien import werkzeug as w

U = "https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/{}_form345.zip"


def rechnen() -> dict:
    k = w.sec_kopf()
    for q in ("2006q1", "2009q1", "2016q1", "2026q3", "2026q4"):
        r = requests.get(U.format(q), headers=k, timeout=300)
        print("###", q, r.status_code, len(r.content), flush=True)
        if not r.ok:
            continue
        z = zipfile.ZipFile(io.BytesIO(r.content))
        print("  Dateien", [(i.filename, i.file_size) for i in z.infolist()])
        if q == "2016q1":
            for n in ("SUBMISSION.tsv", "REPORTINGOWNER.tsv", "NONDERIV_TRANS.tsv"):
                d = pd.read_csv(z.open(n), sep="\t", dtype=str, nrows=200000)
                print("  ", n, d.shape, list(d.columns))
                print(d.head(2).to_dict("records"))
                for c in ("DOCUMENT_TYPE", "RPTOWNER_RELATIONSHIP", "TRANS_CODE", "TRANS_ACQUIRED_DISP_CD", "SECURITY_TITLE", "DIRECT_INDIRECT_OWNERSHIP", "AFF10B5ONE"):
                    if c in d:
                        print("    ", c, d[c].value_counts().head(8).to_dict())
        time.sleep(1)
    return {"start": "probe"}
