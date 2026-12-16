"""Cluster stations by behaviour, using the TRAIN period (2024-2025) only.

Per-station features
  - weekday hourly profile (share of the day's trips in each service hour), clean weekdays
  - weekend hourly profile, clean weekends
  - log daily size, weekend/weekday ratio
  - weekday-off-day ratio (mean daily trips on weekday holidays / clean weekday mean)
  - typhoon day-off ratio (same, typhoon days)
Profiles (42 dims) -> PCA; concatenated with the standardised scalars; K-means k=3..8.
Outputs: data/processed/station_clusters.csv, docs/station_clusters/README.md + figures.
"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
# scikit-learn's compiled neighbors/cluster modules are blocked by this machine's application-control
# policy, so PCA / K-means / silhouette are implemented in numpy (120 stations: trivial cost).


def standardize(a):
    return (a - a.mean(0)) / a.std(0).clip(min=1e-9)


def pca(a, k):
    a = a - a.mean(0)
    u, s, vt = np.linalg.svd(a, full_matrices=False)
    return u[:, :k] * s[:k], (s ** 2 / (s ** 2).sum())[:k]


def kmeans(X, k, n_init=50, seed=0, iters=300):
    rng = np.random.default_rng(seed)
    best = (np.inf, None)
    for _ in range(n_init):
        c = X[[rng.integers(len(X))]]
        while len(c) < k:                                   # k-means++ seeding
            d2 = ((X[:, None] - c[None]) ** 2).sum(-1).min(1)
            c = np.vstack([c, X[rng.choice(len(X), p=d2 / d2.sum())]])
        for _ in range(iters):
            lab = ((X[:, None] - c[None]) ** 2).sum(-1).argmin(1)
            new = np.array([X[lab == j].mean(0) if (lab == j).any() else c[j] for j in range(k)])
            if np.allclose(new, c):
                break
            c = new
        inertia = ((X - c[lab]) ** 2).sum()
        if inertia < best[0]:
            best = (inertia, lab)
    return best[1]


def silhouette(X, lab):
    D = np.sqrt(((X[:, None] - X[None]) ** 2).sum(-1))
    s = []
    for i in range(len(X)):
        same = lab == lab[i]
        if same.sum() <= 1:
            s.append(0.0); continue
        a = D[i, same].sum() / (same.sum() - 1)
        b = min(D[i, lab == j].mean() for j in set(lab) if j != lab[i])
        s.append((b - a) / max(a, b))
    return float(np.mean(s))

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "station_clusters"
DOC.mkdir(parents=True, exist_ok=True)
plt.rcParams["font.family"] = ["Microsoft JhengHei", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False

g = pd.read_pickle(ROOT / "data" / "processed" / "model_table.pkl")
g = g[g.split == "train"]
g["o"] = g.o.astype(str)
first = g.groupby("o").date.min()
g = g[g.o.isin(first[first == first.min()].index)]          # stations with the full train period
HOURS = sorted(g.hour.unique())

clean = g[g.special == 0]
wk, we = clean[clean.dow < 5], clean[clean.dow >= 5]


def profile(x):
    p = x.groupby(["o", "hour"]).n.mean().unstack(fill_value=0)[HOURS]
    return p.div(p.sum(axis=1), axis=0)


pw, pe = profile(wk), profile(we)
day = g.groupby(["o", "date"]).agg(n=("n", "sum"), dow=("dow", "first"), special=("special", "first"),
                                   off=("weekday_off", "first"), ty=("typhoon_off", "first")).reset_index()
wk_mean = day[(day.special == 0) & (day.dow < 5)].groupby("o").n.mean()
we_mean = day[(day.special == 0) & (day.dow >= 5)].groupby("o").n.mean()
sc = pd.DataFrame({
    "log_size": np.log(wk_mean),
    "weekend_ratio": we_mean / wk_mean,
    "holiday_ratio": day[(day.off == 1) & (day.ty == 0)].groupby("o").n.mean() / wk_mean,
    "typhoon_ratio": day[day.ty > 0].groupby("o").n.mean() / wk_mean,
}).loc[pw.index]

prof = np.c_[pw.values, pe.values]
Z_prof, evr = pca(prof, 6)
X = np.c_[standardize(Z_prof), standardize(sc.fillna(sc.median()).values)]
print("PCA explained variance:", evr.round(3), "cum", evr.sum().round(3))

scores, labels = {}, {}
for k in range(3, 9):
    labels[k] = kmeans(X, k)
    scores[k] = silhouette(X, labels[k])
print("silhouette:", {k: round(v, 3) for k, v in scores.items()})
K = int(pd.Series(scores).idxmax())
if len(sys_k := [a for a in __import__("sys").argv[1:] if a.isdigit()]):
    K = int(sys_k[0])
lab = pd.Series(kmeans(X, K, n_init=100), index=pw.index, name="cluster")

summ = sc.assign(cluster=lab, am_peak=pw[[7, 8, 9]].sum(axis=1), pm_peak=pw[[17, 18, 19]].sum(axis=1),
                 night=pw[[22, 23, 0]].sum(axis=1), size=wk_mean)
agg = summ.groupby("cluster").agg(stations=("size", "size"), weekday_daily=("size", "median"),
                                  weekend_ratio=("weekend_ratio", "median"), holiday_ratio=("holiday_ratio", "median"),
                                  typhoon_ratio=("typhoon_ratio", "median"), am_peak_share=("am_peak", "median"),
                                  pm_peak_share=("pm_peak", "median"), night_share=("night", "median")).round(3)
agg["members"] = [", ".join(summ[summ.cluster == c].sort_values("size", ascending=False).index[:8]) for c in agg.index]
print(agg.to_string())

out = lab.reset_index().rename(columns={"index": "o"})
out.to_csv(ROOT / "data" / "processed" / "station_clusters.csv", index=False, encoding="utf-8")
summ.to_csv(DOC / "station_features.csv", encoding="utf-8")

fig, axes = plt.subplots(1, 2, figsize=(13, 4.5), sharey=True)
for c in sorted(lab.unique()):
    m = lab[lab == c].index
    axes[0].plot(HOURS, pw.loc[m].mean() * 100, marker="o", ms=3, label=f"群 {c}（{len(m)} 站）")
    axes[1].plot(HOURS, pe.loc[m].mean() * 100, marker="o", ms=3)
for ax, t in zip(axes, ["平日", "週末"]):
    ax.set_title(f"{t}：每小時佔全天比例"); ax.set_xlabel("時"); ax.grid(alpha=.3)
axes[0].set_ylabel("%"); axes[0].legend(fontsize=9)
fig.tight_layout(); fig.savefig(DOC / "cluster_profiles.png", dpi=130)

fig, ax = plt.subplots(figsize=(6.5, 5))
for c in sorted(lab.unique()):
    m = summ[summ.cluster == c]
    ax.scatter(m.weekend_ratio, m.holiday_ratio, s=np.sqrt(m["size"]) * 2, alpha=.7, label=f"群 {c}")
ax.set_xlabel("週末 ÷ 平日"); ax.set_ylabel("平日放假日 ÷ 平日"); ax.legend(); ax.grid(alpha=.3)
fig.tight_layout(); fig.savefig(DOC / "cluster_scatter.png", dpi=130)
pd.Series(scores).round(3).to_csv(DOC / "silhouette.csv")
print("K =", K)
