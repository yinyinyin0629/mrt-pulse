# 晶圓圖瑕疵辨識：k-NN、PCA+SVM 與 CNN 之比較

Pattern Recognition（圖型辨識）期末專題。以真實產線晶圓圖資料集 **WM-811K** 的 5 類單一瑕疵（Center、Donut、Edge-Loc、Edge-Ring、Scratch，共 4,555 張），比較三種方法的辨識效果，並用另一份資料集 **MixedWM38** 檢驗「換一個資料來源後還準不準」。

## 主要結果

| 方法 | 測驗 1：WM-811K 測試集 macro-F1 | 測驗 2：MixedWM38 macro-F1 | 推論（ms／張） |
|---|---|---|---|
| k-NN（k = 1） | 0.801 | 0.603 | 3.36 |
| PCA + SVM（C = 10、γ = 0.003） | 0.912 | 0.684 | 1.52 |
| CNN（3 次平均） | **0.930 ± 0.005** | 0.622 | **0.33** |

- **CNN 最好**：macro-F1 0.930，加上旋轉／翻轉資料增強後達 0.944。
- **Edge-Loc 最難**：三種方法 F1 都最低，最常和 Scratch 混淆。
- **資料量決定誰勝出**：約 1,000 張以下 PCA+SVM 與 CNN 相當；約 1,800 張以上 CNN 才明顯勝出。
- **換資料來源會大幅下降**（−0.20～−0.31），但每類只要 10 張新資料微調，CNN 就從 0.63 回升到 0.87；每類 100 張達 0.94。k-NN 幾乎沒進步，因為新產線的圖雜點多、彼此不像，最近鄰居仍是舊資料（只有 1.6% 是新樣本）。
- 額外分析：二值 vs 三值輸入、學習曲線、Grad-CAM、t-SNE。

## 資料夾內容

| 路徑 | 內容 |
|---|---|
| `prepare_wm811k.py` | 資料前處理：從 `LSWMD.pkl` 取出 5 類、縮放為 52×52，存成 `wm811k_5class.npz` |
| `wafer_defect_classification.ipynb` | 所有實驗與圖表（已含執行結果，可直接閱讀） |
| `wm811k_5class.npz` | 前處理後的資料（4,555 張，52×52），可跳過前處理直接跑 notebook |
| `results_*.csv` | notebook 輸出的各項結果數字 |
| `figures/` | notebook 輸出的圖，以及報告用的合併圖（`report_*.png`） |
| `tools/run_notebook.py` | 以指令列執行整份 notebook 並存回輸出 |
| `tools/report_figures.py` | 產生報告用的合併混淆矩陣圖 |
| `報告/` | 書面報告（Word） |
| `簡報/` | 期末簡報（PowerPoint，備忘稿附講稿） |
| `proposal/` | 期初 proposal |

## 如何重現

### 1. 下載原始資料（檔案太大，未放在儲存庫）

| 檔案 | 大小 | 來源 | 用途 |
|---|---|---|---|
| `LSWMD.pkl` | 約 2 GB | Kaggle：<https://www.kaggle.com/datasets/qingyi/wm811k-wafer-map> | 主實驗（訓練＋測驗 1）。只在重跑前處理時需要 |
| `Wafer_Map_Datasets.npz` | 約 393 MB | GitHub：<https://github.com/Junliangwangdhu/WaferMap> | 測驗 2 與微調實驗。沒有這個檔案時，notebook 會自動跳過這兩部分 |

兩個檔案都放在本資料夾（和 notebook 同一層）。

### 2. 安裝套件

```bash
pip install numpy pandas scikit-learn matplotlib torch nbclient nbformat ipykernel
```

開發環境：Python 3.13、numpy 2.2、pandas 2.3、scikit-learn 1.7、PyTorch 2.x（CPU 即可，無需 GPU）。

### 3. 執行

```bash
python prepare_wm811k.py          # 產生 wm811k_5class.npz（已附檔，可略過）
python tools/run_notebook.py wafer_defect_classification.ipynb
```

也可以直接用 Jupyter / VS Code 開啟 notebook 依序執行。完整執行在 16 執行緒 CPU 上約 48 分鐘，記憶體約需 5 GB。所有隨機種子固定（資料切分 42、CNN 0／1／2），準確率結果可完全重現；執行時間每次會略有不同。

## 方法摘要

- **前處理**：5 類單一瑕疵、每類最多 1,000 張（Donut 僅 555 張）→ 最近鄰縮放 52×52 → 二值化（不良晶粒 = 1）→ 8:2 分層切分。
- **k-NN**：展平 2,704 維，5-fold CV 以 macro-F1 選 k。
- **PCA + SVM**：PCA 保留 95% 變異（1,198 維）＋ RBF-SVM，C 與 γ 一起搜尋；PCA 放在 Pipeline 內避免資料洩漏。
- **CNN**：3 個卷積區塊（16／32／64）＋ 2 層全連接，約 32 萬參數；Adam、30 epochs，以 10% 驗證集挑最佳 epoch；種子 0／1／2 各訓練一次。

## 參考文獻

1. M.-J. Wu, J.-S. R. Jang, and J.-L. Chen, "Wafer map failure pattern recognition and similarity ranking for large-scale data sets," *IEEE Trans. Semiconductor Manufacturing*, vol. 28, no. 1, pp. 1–12, 2015.
2. J. Wang, C. Xu, Z. Yang, J. Zhang, and X. Li, "Deformable convolutional networks for efficient mixed-type wafer defect pattern recognition," *IEEE Trans. Semiconductor Manufacturing*, vol. 33, no. 4, 2020, doi: 10.1109/TSM.2020.3020985.
3. T. Nakazawa and D. V. Kulkarni, "Wafer map defect pattern classification and image retrieval using convolutional neural network," *IEEE Trans. Semiconductor Manufacturing*, vol. 31, no. 2, pp. 309–314, 2018.
