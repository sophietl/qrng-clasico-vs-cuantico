#!/usr/bin/env python3
"""Harness reproducible: PRNG clasicos, CSPRNG y simulador cuantico (Qiskit Aer).
Flujo por fuente y corrida: captura -> SHA-256 de bits crudos -> pruebas -> tablas.
Sin post-procesamiento (whitening/extractor) sobre ninguna captura."""
import hashlib, json, os, platform, random, secrets, subprocess, sys
import numpy as np
from scipy import stats, special

N = 1_000_000
SEED = 42
ALPHA = 0.01
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
os.makedirs(OUT, exist_ok=True)
HERE = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------- captura
def bits_java(seed):
    path = os.path.join(OUT, f"java_{seed}.bin")
    subprocess.run(["java", "-cp", HERE, "JavaBits", str(seed), str(N), "bits", path],
                   check=True, capture_output=True)
    return np.fromfile(path, dtype=np.uint8)


def bits_mt(seed):
    r = random.Random(seed)
    return np.array([r.getrandbits(1) for _ in range(N)], dtype=np.uint8)


def bits_secrets(_seed=None):
    return np.array([secrets.randbits(1) for _ in range(N)], dtype=np.uint8)


def bits_aer(seed):
    from qiskit import QuantumCircuit
    from qiskit_aer import AerSimulator
    qc = QuantumCircuit(1, 1)
    qc.h(0)
    qc.measure(0, 0)
    job = AerSimulator().run(qc, shots=N, memory=True, seed_simulator=seed)
    mem = job.result().get_memory()
    return (np.frombuffer("".join(mem).encode(), dtype=np.uint8) - 48).astype(np.uint8)


SOURCES = {
    "java.util.Random": (bits_java, True),
    "MT19937": (bits_mt, True),
    "secrets": (bits_secrets, False),
    "Qiskit Aer": (bits_aer, True),
}


# ---------------------------------------------------------------- pruebas
def monobit(b):
    s = int(np.sum(2 * b.astype(np.int64) - 1))
    return float(special.erfc(abs(s) / np.sqrt(len(b)) / np.sqrt(2)))


def runs(b):
    n = len(b)
    pi = b.mean()
    if abs(pi - 0.5) >= 2 / np.sqrt(n):
        return 0.0
    v = 1 + int(np.sum(b[1:] != b[:-1]))
    return float(special.erfc(abs(v - 2 * n * pi * (1 - pi)) /
                              (2 * np.sqrt(2 * n) * pi * (1 - pi))))


def chi2_blocks(b, k=8):
    m = len(b) // k
    x = b[: m * k].reshape(m, k)
    vals = x @ (1 << np.arange(k - 1, -1, -1))
    obs = np.bincount(vals, minlength=1 << k)
    exp = m / (1 << k)
    chi = float(np.sum((obs - exp) ** 2 / exp))
    return float(stats.chi2.sf(chi, (1 << k) - 1))


def autocorr1(b):
    n = len(b)
    a = int(np.sum(b[:-1] ^ b[1:]))
    z = 2 * (a - (n - 1) / 2) / np.sqrt(n - 1)
    return float(special.erfc(abs(z) / np.sqrt(2)))


TESTS = [("Monobit", monobit), ("Rachas", runs),
         ("$\\chi^2$ (bloques 8 bits)", chi2_blocks), ("Autocorr. lag 1", autocorr1)]


def sha(b):
    return hashlib.sha256(b.tobytes()).hexdigest()


# ---------------------------------------------------------------- experimento
def main():
    res = {"runs": {}, "meta": {}}
    for run in (1, 2):
        res["runs"][run] = {}
        for name, (fn, seeded) in SOURCES.items():
            b = fn(SEED if seeded else None)
            assert len(b) == N and set(np.unique(b)) <= {0, 1}
            np.save(os.path.join(OUT, f"bits_{name.replace('.', '_').replace(' ', '_')}_run{run}.npy"),
                    np.packbits(b))
            res["runs"][run][name] = {
                "sha256": sha(b), "prop1": float(b.mean()),
                "p": {t: fn_t(b) for t, fn_t in TESTS},
            }
            print(run, name, res["runs"][run][name]["prop1"], flush=True)

    k = len(TESTS) * len(SOURCES)          # pruebas realmente ejecutadas en la corrida 1
    res["meta"] = {
        "N": N, "seed": SEED, "alpha": ALPHA, "k": k, "alpha_adj": ALPHA / k,
        "python": platform.python_version(), "numpy": np.__version__,
        "java": next((l for l in subprocess.run(["java", "-version"], capture_output=True, text=True)
                      .stderr.splitlines() if " version " in l), "desconocido"),
    }
    import qiskit, qiskit_aer, scipy
    res["meta"].update({"qiskit": qiskit.__version__, "qiskit_aer": qiskit_aer.__version__,
                        "scipy": scipy.__version__})
    json.dump(res, open(os.path.join(OUT, "results.json"), "w"), indent=2)
    latex_tables(res)


def latex_tables(res):
    aa = res["meta"]["alpha_adj"]
    r1, r2 = res["runs"][1], res["runs"][2]
    names = list(SOURCES)
    esc = lambda s: s.replace("_", "\\_")
    # Tabla 1: pruebas, corrida 1
    L = ["\\begin{tabular}{lrrrrrc}", "\\toprule",
         "Fuente & Prop. 1s & " + " & ".join(t for t, _ in TESTS) + " & Resultado \\\\", "\\midrule"]
    for n in names:
        d = r1[n]
        ps = [d["p"][t] for t, _ in TESTS]
        ok = all(p >= aa for p in ps)
        L.append(f"\\texttt{{{esc(n)}}} & {d['prop1']:.5f} & " +
                 " & ".join(f"{p:.4f}" for p in ps) + f" & {'Pasa' if ok else 'Falla'} \\\\")
    L += ["\\bottomrule", "\\end{tabular}"]
    open(os.path.join(OUT, "tabla_pruebas.tex"), "w").write("\n".join(L) + "\n")
    # Tabla 2: reproducibilidad
    L = ["\\begin{tabular}{lllcr}", "\\toprule",
         "Fuente & SHA-256 corrida 1 & SHA-256 corrida 2 & Bit a bit & $|\\Delta$ prop. 1s$|$ \\\\", "\\midrule"]
    for n in names:
        a, b2 = r1[n], r2[n]
        L.append(f"\\texttt{{{esc(n)}}} & \\texttt{{{a['sha256'][:12]}}} & \\texttt{{{b2['sha256'][:12]}}} & "
                 f"{'Igual' if a['sha256'] == b2['sha256'] else 'Distinto'} & {abs(a['prop1'] - b2['prop1']):.5f} \\\\")
    L += ["\\bottomrule", "\\end{tabular}"]
    open(os.path.join(OUT, "tabla_reproducibilidad.tex"), "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
