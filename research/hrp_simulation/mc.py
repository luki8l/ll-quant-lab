"""Simulationsexperiment aus López de Prado (2016). Die C-Fassung wird zuerst gegen lab/weights.py geprüft."""
import ctypes, json, subprocess, sys
from pathlib import Path
import numpy as np
H = Path(__file__).parent; sys.path.insert(0, str(H.parents[1]))
from lab.weights import hrp, inverse_variance as ivp, min_variance as minvar
so = "/tmp/mc.so"; subprocess.run(["gcc", "-O3", "-march=native", "-shared", "-fPIC", "-o", so, str(H / "mc.c"), "-lm"], check=True)
L = ctypes.CDLL(so); D = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
for f in ("w_hrp", "w_ivp", "w_minvar"): getattr(L, f).argtypes = [D, D]; getattr(L, f).restype = None
L.run.argtypes = [ctypes.c_int, ctypes.c_uint64, D]; L.run.restype = None
rng = np.random.default_rng(1); worst = 0.0
for _ in range(500):
    c = np.cov(rng.normal(size=(60, 10)) @ rng.normal(size=(10, 10)), rowvar=False).copy(order="C")
    for f, g in (("w_hrp", hrp), ("w_ivp", ivp), ("w_minvar", minvar)):
        w = np.zeros(10); getattr(L, f)(c, w); worst = max(worst, float(np.abs(w - g(c)).max()))
assert worst < 1e-6, worst
out = np.zeros((10000, 3)); L.run(10000, 12345, out)
var = out.var(axis=0, ddof=1); res = {"abweichung_c_python": worst, "iterationen": 10000, "varianz": dict(zip(["hrp", "ivp", "minvar"], var.tolist())), "std": dict(zip(["hrp", "ivp", "minvar"], out.std(axis=0, ddof=1).tolist()))}
res["seeds"] = []
for sd in range(1, 11):
    o = np.zeros((10000, 3)); L.run(10000, sd, o); res["seeds"].append(o.var(axis=0, ddof=1).tolist())
a = np.array(res["seeds"]); print(json.dumps({k: v for k, v in res.items() if k != "seeds"}, indent=1)); print("Streuung über 10 Seeds", a.mean(0).round(4), a.min(0).round(4), a.max(0).round(4))
(H / "mc.json").write_text(json.dumps(res, indent=1))
