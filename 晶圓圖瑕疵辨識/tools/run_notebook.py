"""執行 notebook 並把輸出（表格、圖）存回檔案。
用法：python run_notebook.py [notebook路徑] [--smoke 工作資料夾]
--smoke：縮小設定的快速測試，在另一個資料夾執行，不會覆蓋正式結果。
"""
import sys, os, shutil, time
import nbformat
from nbclient import NotebookClient

nb_path = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else "wafer_defect_classification.ipynb")
nb = nbformat.read(nb_path, as_version=4)
workdir = os.path.dirname(nb_path)
out_path = nb_path

if "--smoke" in sys.argv:
    workdir = os.path.abspath(sys.argv[sys.argv.index("--smoke") + 1])
    os.makedirs(workdir, exist_ok=True)
    shutil.copy(os.path.join(os.path.dirname(nb_path), "wm811k_5class.npz"), workdir)
    for c in nb.cells:
        if c.cell_type == "code":
            c.source = (c.source.replace("EPOCHS, BATCH, LR = 30, 64, 1e-3", "EPOCHS, BATCH, LR = 1, 64, 1e-3")
                        .replace("C_GRID = [0.1, 1, 10, 100]", "C_GRID = [1, 10]")
                        .replace("GAMMA_GRID = [0.001, 0.003, 0.01, 0.03]", "GAMMA_GRID = [0.003, 0.01]"))
    out_path = os.path.join(workdir, "smoke.ipynb")

t0 = time.time()
client = NotebookClient(nb, timeout=None, kernel_name="python3", resources={"metadata": {"path": workdir}})
try:
    client.execute()
finally:
    nbformat.write(nb, out_path)
    print(f"saved {out_path} ({(time.time() - t0) / 60:.1f} min)")
