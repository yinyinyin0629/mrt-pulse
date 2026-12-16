"""報告用的合併圖：三種方法的混淆矩陣並排（同源、跨資料集各一張）。
直接取用 notebook 裡的程式碼（同一份資料切分、同一組最佳參數、同一個 CNN 種子），並檢查數字與 notebook 一致。
"""
import json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import sys
NB = sys.argv[1] if len(sys.argv) > 1 else "wafer_defect_classification.ipynb"
nb = json.load(open(NB, encoding="utf-8"))
srcs = [c["source"] if isinstance(c["source"], str) else "".join(c["source"])
        for c in nb["cells"] if c["cell_type"] == "code"]
g = {"display": lambda *a, **k: None}
plt.show = lambda *a, **k: None
exec(srcs[0], g)                                    # setup
exec(srcs[1], g)                                    # load data
exec(srcs[4], g)                                    # split
exec(srcs[5], g)                                    # helpers
cnn_src = next(s for s in srcs if "class WaferCNN" in s)
exec(cnn_src[:cnn_src.index("cnn_runs = run_cnn(")], g)   # CNN definitions only

from sklearn.neighbors import KNeighborsClassifier
from sklearn.decomposition import PCA
from sklearn.svm import SVC
from sklearn.pipeline import Pipeline
from sklearn.metrics import confusion_matrix

Xtr, Xte, ytr, yte = g["Xtr_flat"], g["Xte_flat"], g["y_train"], g["y_test"]
CL, SEED = g["CLASSES"], g["SEED"]
knn = KNeighborsClassifier(n_neighbors=1).fit(Xtr, ytr)
svm = Pipeline([("pca", PCA(n_components=0.95, svd_solver="full", random_state=SEED)),
                ("svm", SVC(kernel="rbf", C=10, gamma=0.003))]).fit(Xtr, ytr)
model, *_ = g["train_cnn"](g["X_train"], ytr, 2)          # seed 2 = median run in notebook
pred = {"k-NN": knn.predict(Xte), "PCA+SVM": svm.predict(Xte), "CNN": g["cnn_predict"](model, g["X_test"])}
for k, v in pred.items():
    print(k, "macro-F1", round(g["metrics"](yte, v)["F1"], 4))

# MixedWM38
dm = np.load("Wafer_Map_Datasets.npz"); Xm_all, Ym_all = dm["arr_0"], dm["arr_1"]
order = ["Center", "Donut", "Edge-Loc", "Edge-Ring", "Loc", "Near-Full", "Scratch", "Random"]
single = Ym_all.sum(1) == 1
sel = [np.where(single & (Ym_all[:, order.index(n)] == 1))[0] for n in CL]
ym = np.concatenate([np.full(len(s), c) for c, s in enumerate(sel)])
Xm = (Xm_all[np.concatenate(sel)] == 2).astype(np.float32)
cross = {"k-NN": knn.predict(Xm.reshape(len(Xm), -1)), "PCA+SVM": svm.predict(Xm.reshape(len(Xm), -1)),
         "CNN": g["cnn_predict"](model, Xm)}
for k, v in cross.items():
    print("cross", k, "macro-F1", round(g["metrics"](ym, v)["F1"], 4))

short = ["Center", "Donut", "E-Loc", "E-Ring", "Scratch"]
def triple(preds, ytrue, title, out):
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.4))
    for ax, (name, yp) in zip(axes, preds.items()):
        cm = confusion_matrix(ytrue, yp, normalize="true")
        ax.imshow(cm, cmap="Blues", vmin=0, vmax=1)
        for i in range(5):
            for j in range(5):
                ax.text(j, i, f"{cm[i, j]:.2f}", ha="center", va="center", fontsize=11,
                        color="white" if cm[i, j] > 0.6 else "black")
        ax.set_xticks(range(5), short, fontsize=10, rotation=30); ax.set_yticks(range(5), short, fontsize=10)
        ax.set_xlabel("Predicted", fontsize=11)
        if ax is axes[0]: ax.set_ylabel("True", fontsize=11)
        ax.set_title(f"{name}  (macro-F1 {g['metrics'](ytrue, yp)['F1']:.3f})", fontsize=12)
    fig.suptitle(title, fontsize=13, y=0.985)
    plt.tight_layout(rect=(0, 0, 1, 0.93)); plt.savefig(out, dpi=200, bbox_inches="tight", pad_inches=0.08); plt.close()

triple(pred, yte, "WM-811K test set (row-normalized)", "figures/report_cm_main.png")
triple(cross, ym, "Trained on WM-811K, tested on MixedWM38 (row-normalized)", "figures/report_cm_cross.png")

# CNN 分錯樣本（與 notebook 相同的抽樣方式），加大列距避免標籤蓋到上一排的圖
yp, Xt = pred["CNN"], g["X_test"]
wrong = np.where(yte != yp)[0]
pick = np.random.default_rng(0).choice(wrong, min(12, len(wrong)), replace=False)
fig, axes = plt.subplots(2, 6, figsize=(12, 4.8))
for ax in axes.ravel(): ax.axis("off")
for ax, k in zip(axes.ravel(), pick):
    ax.imshow(Xt[k], cmap="gray_r", vmin=0, vmax=1)
    ax.set_title(f"T: {CL[yte[k]]}\nP: {CL[yp[k]]}", fontsize=9)
fig.suptitle("CNN - misclassified test samples (T = true, P = predicted)", fontsize=11, y=0.99)
plt.subplots_adjust(left=0.02, right=0.98, bottom=0.02, top=0.83, wspace=0.1, hspace=0.45)
plt.savefig("figures/report_errors_CNN.png", dpi=200); plt.close()
print("done")
