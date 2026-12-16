"""
從 WM-811K (LSWMD.pkl) 抽出 5 類單一瑕疵，統一縮放成 52x52，存成小檔案 wm811k_5class.npz。
只需要執行一次（約 1～3 分鐘，需要約 5 GB 記憶體）。

輸出內容：
  X      : (N, 52, 52) uint8，像素值 0 = 晶圓外、1 = 正常晶粒、2 = 不良晶粒（保留原始三種值）
  y      : (N,) int，0=Center 1=Donut 2=Edge-Loc 3=Edge-Ring 4=Scratch
  orig_h, orig_w : 每張圖縮放前的原始大小
  counts : 各類在 WM-811K 中的總張數（抽樣前）
"""
import sys
import numpy as np
import pandas as pd

# LSWMD.pkl 是用很舊的 pandas 存的，新版 pandas 讀取時找不到舊的模組路徑，這裡補上對應
import pandas.core.indexes as _idx
sys.modules.setdefault("pandas.indexes", _idx)
import pandas.core.indexes.base as _base
sys.modules.setdefault("pandas.indexes.base", _base)

CLASSES = ["Center", "Donut", "Edge-Loc", "Edge-Ring", "Scratch"]
SIZE = 52
N_PER_CLASS = 1000
SEED = 42


def resize_nearest(img, size=SIZE):
    """最近鄰縮放：只會複製或略過原本的像素，不會產生 0/1/2 以外的值。"""
    h, w = img.shape
    rows = np.minimum(((np.arange(size) + 0.5) * h / size).astype(int), h - 1)
    cols = np.minimum(((np.arange(size) + 0.5) * w / size).astype(int), w - 1)
    return img[np.ix_(rows, cols)]


def get_label(x):
    """failureType 欄位存成 [['Center']] 這種巢狀陣列，沒標籤的是空陣列。"""
    x = np.asarray(x)
    return str(x.ravel()[0]) if x.size > 0 else None


def main(pkl_path="LSWMD.pkl", out_path="wm811k_5class.npz"):
    print("reading", pkl_path, "...")
    df = pd.read_pickle(pkl_path)
    print("total wafer maps:", len(df))

    df["label"] = df["failureType"].apply(get_label)
    labeled = df["label"].notna()
    print("labeled:", int(labeled.sum()))
    print(df.loc[labeled, "label"].value_counts().to_string())

    rng = np.random.default_rng(SEED)
    X, y, oh, ow, counts = [], [], [], [], []
    for c, name in enumerate(CLASSES):
        idx = np.where(df["label"].values == name)[0]
        counts.append(len(idx))
        n = min(N_PER_CLASS, len(idx))
        chosen = np.sort(rng.choice(idx, size=n, replace=False))
        for k in chosen:
            m = np.asarray(df["waferMap"].iloc[k], dtype=np.uint8)
            X.append(resize_nearest(m)); y.append(c); oh.append(m.shape[0]); ow.append(m.shape[1])
        print(f"{name:10s}: {len(idx):5d} available, {n} sampled")

    X = np.stack(X); y = np.array(y)
    assert set(np.unique(X)) <= {0, 1, 2}, np.unique(X)
    np.savez_compressed(out_path, X=X, y=y, orig_h=np.array(oh), orig_w=np.array(ow),
                        counts=np.array(counts), classes=np.array(CLASSES))
    print("saved", out_path, X.shape)


if __name__ == "__main__":
    main(*sys.argv[1:])
