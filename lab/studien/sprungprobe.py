"""Hilfslauf: Vergleichswerte nach der Gegenprüfung neu, dazu der Abendlauf mit echten Quellen, ohne etwas zu speichern."""
from lab import spruenge as s
from lab.sprungbasis import basis_rechnen


def rechnen() -> dict:
    s.main([])
    return {"urteil": "teils", "basis": basis_rechnen()}
