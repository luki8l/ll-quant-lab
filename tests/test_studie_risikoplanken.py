"""Nr. 33 Risiko-Leitplanken mit erfundenen Daten."""
import numpy as np

from lab.studien.risikoplanken import GITTER, lauf, p_wert, satz_fuer, tabelle, urteilen

Z0 = np.zeros((4, 50))


def test_ohne_schwankung_ist_p_null_oder_eins():
    # Ohne Rendite und Schwankung reicht w genau h Jahre, wenn h * w <= 1
    P = tabelle(0.0, 0.0, 10, Z0)
    i = int(np.searchsorted(GITTER, 0.1))
    assert P[i, 10] == 1 and P[i + 1, 10] == 0 and P[0, 10] == 1 and satz_fuer(P, 10, 0.8) == 0.1


def test_p_sinkt_mit_satz_und_dauer():
    P = tabelle(0.03, 0.12, 30)
    assert np.all(np.diff(P[:, 30]) <= 1e-12) and np.all(np.diff(P[200, :]) <= 1e-12)


def test_heutiger_satz_nimmt_den_naechsthoeheren_gitterpunkt():
    P = tabelle(0.0, 0.0, 10, Z0)
    assert p_wert(P, np.array([0.1001]), 10)[0] == 0 and p_wert(P, np.array([0.0999]), 10)[0] == 1


def test_erhoehung_bei_hundert_prozent():
    # Mit 0 % Rendite und 5 % Satz über 10 Jahre ist P immer 100 %, also wird auf das 80-%-Niveau erhöht
    P = tabelle(0.0, 0.0, 10, Z0)
    x = lauf(np.zeros(200), np.zeros(200), P, np.array([0]), 10, 0.05, pfad=True)
    assert x["hoch"][0] > 0 and x["einkommen"][1, 0] > 1


def test_kuerzung_bei_tiefer_wahrscheinlichkeit():
    # Starker Verlust im ersten Jahr: der Satz wird zu hoch, P fällt unter 25 %, es wird gekürzt
    P = tabelle(0.0, 0.0, 20, Z0)
    m = np.zeros(400)
    m[:12] = -0.05
    x = lauf(m, np.zeros(400), P, np.array([0]), 20, 0.05, pfad=True)
    assert x["kurz"][0] > 0 and x["einkommen"][1, 0] < 1 and x["weg"][0] == -1


def test_urteil():
    assert urteilen(1.0, 0.05, 0.6) == "haelt" and urteilen(1.0, 0.3, 0.6) == "teils" and urteilen(1.0, 0.7, 0.6) == "kippt" and urteilen(0.98, 0.05, 0.6) == "kippt"
