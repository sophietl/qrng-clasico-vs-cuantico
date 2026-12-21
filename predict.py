#!/usr/bin/env python3
"""Demo de predictibilidad: recuperacion de estado de java.util.Random (LCG 48 bits)
y de MT19937, contra secrets (CSPRNG). Mide el % de salidas futuras predichas."""
import json, os, random, secrets, subprocess
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
M, A, MASK = 0x5DEECE66D, 0xB, (1 << 48) - 1
NPRED = 1000


# ------------------------------------------------ java.util.Random
def java_ints(seed, n):
    p = os.path.join(OUT, f"java_ints_{seed}.txt")
    subprocess.run(["java", "-cp", HERE, "JavaBits", str(seed), str(n), "ints", p],
                   check=True, capture_output=True)
    return [int(x) for x in open(p).read().split()]


def next_int(state):
    state = (state * M + A) & MASK
    v = (state >> 16) & 0xFFFFFFFF
    return state, v - (1 << 32) if v >= (1 << 31) else v


def recover_java(x1, x2, x3):
    """Con 2 salidas consecutivas se fijan los 32 bits altos de s1 y se prueban los 2^16 bajos;
    una tercera salida desambigua."""
    u1, u2, u3 = x1 & 0xFFFFFFFF, x2 & 0xFFFFFFFF, x3 & 0xFFFFFFFF
    cands = []
    for low in range(1 << 16):
        s1 = (u1 << 16) | low
        s2 = (s1 * M + A) & MASK
        if (s2 >> 16) == u2:
            s3 = (s2 * M + A) & MASK
            if (s3 >> 16) == u3:
                cands.append(s3)
    return cands


def attack_java(seed=42):
    xs = java_ints(seed, 3 + NPRED)
    cands = recover_java(*xs[:3])
    ok = 0
    st = cands[0]
    for t in xs[3:]:
        st, v = next_int(st)
        ok += (v == t)
    return {"observadas": 3, "candidatos_estado": len(cands), "aciertos": ok, "total": NPRED}


# ------------------------------------------------ MT19937
def unshift_right(y, s):
    r = y
    for _ in range(32 // s + 1):
        r = y ^ (r >> s)
    return r & 0xFFFFFFFF


def unshift_left(y, s, mask):
    r = y
    for _ in range(32 // s + 1):
        r = y ^ ((r << s) & mask)
    return r & 0xFFFFFFFF


def untemper(y):
    y = unshift_right(y, 18)
    y = unshift_left(y, 15, 0xEFC60000)
    y = unshift_left(y, 7, 0x9D2C5680)
    y = unshift_right(y, 11)
    return y


def attack_mt(gen32, bitwise):
    obs = [gen32() for _ in range(624)]
    clone = random.Random()
    clone.setstate((3, tuple(untemper(v) for v in obs) + (624,), None))
    ok_exact = ok_bits = 0
    for _ in range(NPRED):
        real, pred = gen32(), clone.getrandbits(32)
        ok_exact += (real == pred)
        ok_bits += 32 - bin(real ^ pred).count("1")
    return {"observadas": 624, "aciertos_exactos": ok_exact, "total": NPRED,
            "acierto_bits": ok_bits / (32 * NPRED)}


def main():
    res = {"java.util.Random": attack_java()}
    r = random.Random(42)
    res["MT19937"] = attack_mt(lambda: r.getrandbits(32), True)
    res["secrets"] = attack_mt(lambda: secrets.randbits(32), True)
    json.dump(res, open(os.path.join(OUT, "prediccion.json"), "w"), indent=2)
    j, m, s = res["java.util.Random"], res["MT19937"], res["secrets"]
    L = ["\\begin{tabular}{llrr}", "\\toprule",
         "Fuente & Ataque & Salidas observadas & Predichas correctamente \\\\", "\\midrule",
         f"\\texttt{{java.util.Random}} & Recuperaci\\'on de estado LCG & {j['observadas']} & "
         f"{j['aciertos']}/{j['total']} ({100 * j['aciertos'] / j['total']:.1f}\\%) \\\\",
         f"\\texttt{{MT19937}} & Inversi\\'on del temper & {m['observadas']} & "
         f"{m['aciertos_exactos']}/{m['total']} ({100 * m['aciertos_exactos'] / m['total']:.1f}\\%) \\\\",
         f"\\texttt{{secrets}} & Mismo ataque (MT) & {s['observadas']} & "
         f"{s['aciertos_exactos']}/{s['total']} exactas; {100 * s['acierto_bits']:.1f}\\% de bits \\\\",
         "\\bottomrule", "\\end{tabular}"]
    open(os.path.join(OUT, "tabla_prediccion.tex"), "w").write("\n".join(L) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
