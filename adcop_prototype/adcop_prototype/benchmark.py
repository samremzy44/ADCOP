"""Simulate learners with known mastery and compare adaptive vs random selection."""
import numpy as np

from app.assessment import Engine, Graph

G = Graph()
SYN = {f"{k}#{j}": dict(id=f"{k}#{j}", node=k, slip=0.10, guess=0.25) for k in G.ids for j in range(6)}


def run(mode, K, n=150, seed=1):
    eng = Engine(G, SYN, n=10000)
    truth = Engine(G, {}, n=n, p_root=0.5, p_ok=0.75, p_leak=0.15, seed=99).M
    rng = np.random.default_rng(seed)
    hit = tot = 0
    acc = []
    for L in range(n):
        T = truth[L]
        lw = np.zeros(len(eng.M))
        asked = set()
        for _ in range(K):
            marg = eng.marginals(lw)
            iid = (
                eng.next_item(marg, asked)
                if mode == "adaptive"
                else rng.choice([i for i in SYN if i not in asked])
            )
            asked.add(iid)
            node = G.idx[SYN[iid]["node"]]
            ok = rng.random() < (0.9 if T[node] else 0.25)
            lw += eng.loglik(iid, ok)
        marg = eng.marginals(lw)
        acc.append(((marg >= 0.5) == T).mean())
        tf = {
            G.ids[i]
            for i in range(len(T))
            if not T[i] and all(T[G.idx[p]] for p in G.parents[G.ids[i]])
        }
        if tf:
            tot += 1
            rc = eng.root_causes(marg)
            hit += bool(rc and rc[0] in tf)
    return np.mean(acc), hit / max(tot, 1)


if __name__ == "__main__":
    print(f"{'mode':9}{'K':>3}  node-accuracy  root-cause-hit")
    for K in (6, 10, 14):
        for mode in ("random", "adaptive"):
            accuracy, hit = run(mode, K)
            print(f"{mode:9}{K:>3}  {accuracy:13.1%}  {hit:14.1%}")
