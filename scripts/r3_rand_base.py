# -*- coding: utf-8 -*-
import sys, numpy as np, pandas as pd
sys.path.insert(0, "scripts")
import r3_core as rc
inst = rc.Instance(rc.load_df_via())
refs = {r: rc._ref_cols(inst, r) for r in rc.REFEREES}
W = rc.dirichlet_weights(rc.W_AHP, 200.0, int(sys.argv[2]), int(sys.argv[1]))
rng = np.random.default_rng(int(sys.argv[1]))
out = []
for d, w in enumerate(W):
    ridx = rng.choice(len(inst.trios), size=100, replace=False)
    for ref, cols in refs.items():
        f = [np.zeros(inst.N) for _ in range(3)]
        for (c, g), wj in zip(cols, w):
            f[g - 1] += c * wj
        F1, F2, F3 = (f[0][inst.T0] + f[0][inst.T1] + f[0][inst.T2], f[1][inst.T0] + f[1][inst.T1] + f[1][inst.T2], f[2][inst.T0] + f[2][inst.T1] + f[2][inst.T2])
        n = 0
        for i in ridx:
            weak = (F1 <= F1[i] + rc.EPS) & (F2 <= F2[i] + rc.EPS) & (F3 >= F3[i] - rc.EPS)
            strict = (F1 < F1[i] - rc.EPS) | (F2 < F2[i] - rc.EPS) | (F3 > F3[i] + rc.EPS)
            weak[i] = False
            n += int(not (weak & strict).any())
        out.append((d, ref, n / 100.0))
    if (d + 1) % 10 == 0:
        print(d + 1, flush=True)
df = pd.DataFrame(out, columns=["draw", "ref", "rand_q2"])
df.to_csv("outputs/r3/x5_random_base_s%s.csv" % sys.argv[1], index=False)
print(df.groupby("ref").rand_q2.mean())
