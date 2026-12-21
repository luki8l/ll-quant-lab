"""Familien-Fallstudie Teil 2 mit erfundenen Daten."""
import numpy as np

from lab.loesung import KOSTEN_WECHSEL, gefiltert, lage


def test_signal_erst_im_uebernaechsten_monat():
    # 12 Monate Anstieg, dann ein starker Fall im Monat 12: Signal am Ende von Monat 12, Cash ab Monat 14
    a = [0.01] * 12 + [-0.30] + [0.0] * 10
    drin = lage(a)
    assert drin[13] == 1 and drin[14] == 0


def test_erste_monate_in_aktien():
    assert np.all(lage([-0.05] * 20)[:11] == 1)


def test_cash_und_wechselkosten():
    a = [0.01] * 12 + [-0.30] + [0.0] * 10
    r = {"aktien": a, "cash": [0.002] * len(a)}
    neu, drin = gefiltert(r)
    assert abs(neu[14] - ((1.002) * (1 - KOSTEN_WECHSEL) - 1)) < 1e-12 and abs(neu[15] - 0.002) < 1e-12
