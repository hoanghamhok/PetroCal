"""So dữ liệu mới với dữ liệu mô hình đã học, và sai số của mô hình qua từng tháng.

python -m ml.drift
"""

import json
import sys

import numpy as np

from ml import registry
from ml.data import months, read_trips
from ml.features import NAMES, TYPES
from ml.train import score
from pipelines.config import ROOT

REPORTS = ROOT / "data" / "reports"


def shares(values: np.ndarray, edges: np.ndarray | None) -> np.ndarray:
    counts = (
        np.bincount(values.astype(int), minlength=266)
        if edges is None
        else np.histogram(values, edges)[0]
    )
    # Nhóm rỗng cho một phần rất nhỏ để không phải chia cho 0.
    return np.maximum(counts / len(values), 1e-6)


def psi(old: np.ndarray, new: np.ndarray, category: bool = False) -> float:
    """Population Stability Index. Dưới 0,1 là ổn định, trên 0,25 là đã khác hẳn."""
    edges = None
    if not category:
        edges = np.unique(np.quantile(old, np.linspace(0, 1, 11)))
        edges[0], edges[-1] = -np.inf, np.inf
    before, after = shares(old, edges), shares(new, edges)
    return float(((after - before) * np.log(after / before)).sum())


def report() -> dict:
    model = registry.current()
    learned, newest = model.info["learn"], months()[-1]
    trips = {month: read_trips(month, model.centers) for month in months()}
    (x_old, y_old), (x_new, y_new) = trips[learned], trips[newest]
    drift = {
        name: psi(x_old[:, i], x_new[:, i], category=TYPES[i] == "c")
        for i, name in enumerate(NAMES[:5])
    }
    drift["minutes"] = psi(y_old, y_new)
    errors = {month: score(y, model.predict(x)) for month, (x, y) in trips.items()}
    return {"model": model.info["version"], "learned": learned, "newest": newest} | {
        "psi": {name: round(value, 4) for name, value in drift.items()},
        "median_minutes": {month: round(float(np.median(y)), 2) for month, (_, y) in trips.items()},
        "errors": {m: {k: round(v, 3) for k, v in error.items()} for m, error in errors.items()},
    }


if __name__ == "__main__":
    if registry.current() is None:
        print("Chưa có mô hình nào để so.")
        sys.exit()
    result = report()
    REPORTS.mkdir(parents=True, exist_ok=True)
    text = json.dumps(result, ensure_ascii=False, indent=1)
    (REPORTS / f"drift-{result['newest']}.json").write_text(text, "utf-8")
    print(text)
