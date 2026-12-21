"""Nr. 32 Leitplanken mit erfundenen Daten."""
import numpy as np

from lab.studien.leitplanken import lauf, urteilen

Z = np.zeros(600)


def test_ohne_rendite_greift_der_kapitalschutz():
    # 5 % im Jahr, keine Rendite, keine Inflation: Nach vier Jahren liegt der Satz über 6 %, der Betrag sinkt um 10 %
    x = lauf(Z, Z, np.array([0]), 40, 0.05, pfad=True)
    e = x["einkommen"][:, 0]
    assert e[0] == 1 and e[3] == 1 and abs(e[4] - 0.9) < 1e-9 and x["tief"][0] < 1


def test_kapitalschutz_endet_15_jahre_vor_schluss():
    x = lauf(Z, Z, np.array([0]), 16, 0.05, pfad=True)
    assert np.all(x["einkommen"][:, 0] == 1)


def test_wohlstand_erhoeht_bei_guten_jahren():
    # Nach einem Jahr mit 2 % im Monat liegt der Satz noch knapp über 4 %, nach zwei Jahren darunter
    x = lauf(np.full(600, 0.02), Z, np.array([0]), 3, 0.05, pfad=True)
    assert x["einkommen"][1, 0] == 1 and abs(x["einkommen"][2, 0] - 1.1) < 1e-9


def test_inflation_hoechstens_sechs_prozent():
    p = np.full(600, 0.01)
    x = lauf(np.full(600, 0.012), p, np.array([0]), 2, 0.04, pfad=True)
    assert abs(x["einkommen"][1, 0] - 1.06 / 1.01 ** 12) < 1e-9


def test_fester_betrag_geht_aus():
    x = lauf(Z, Z, np.array([0, 5]), 25, 0.05, regeln=False)
    assert list(x["weg"]) == [240, 240] and list(x["tief"]) == [0, 0]


def test_urteil():
    assert urteilen(0.995, 0.05) == "haelt" and urteilen(0.995, 0.3) == "teils" and urteilen(0.96, 0.0) == "teils" and urteilen(0.9, 0.0) == "kippt"


def test_krisenfenster_stoppt_frueher_und_zaehlt_restjahre_vom_ganzen_plan():
    x = lauf(Z, Z, np.array([590]), 50, 0.05, fenster=10, monate=10)
    assert abs(x["tiefstand"][0] - (100 - 10 * 5 / 12)) < 1e-9
