"""Huấn luyện, so ba cách dự đoán, và chỉ thay mô hình đang dùng khi mô hình mới tốt hơn.

python -m ml.train                    ba tháng mới nhất: học, chọn tham số, rồi thi
python -m ml.train --sample 200000    chạy thử nhanh trên một phần dữ liệu
python -m ml.train --months 2026-09 2026-08 2026-10    tự chọn tháng học, tháng tune, tháng thi
mlflow ui --backend-store-uri sqlite:///data/mlflow.db    xem mọi lần chạy

Chia theo thời gian chứ không trộn ngẫu nhiên: ngoài đời, mô hình luôn học từ quá khứ và đoán tương
lai. Trộn ngẫu nhiên thì nó được xem trước các chuyến cùng giờ, cùng ngày kẹt xe với đề thi.

Chọn xong tham số thì học lại từ đầu trên tháng chọn tham số, vì tháng gần nhất giống tháng sắp tới
hơn. Bản học lại này mới là bản đem thi và đưa vào dùng.
"""

import argparse
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import mlflow
import numpy as np

from ml import registry
from ml.data import months, read_centers, read_names, read_trips
from ml.models import Boosted, Linear, RouteMedian
from ml.registry import Model
from pipelines.config import VN

# Tốt hơn chưa tới 1% thì chưa đáng để thay mô hình đang chạy.
WORTH_CHANGING = 0.99

CANDIDATES: dict[str, Callable] = {
    "trung vị theo tuyến": RouteMedian,
    "tuyến tính": Linear,
    "xgboost, sâu 8": lambda: Boosted(max_depth=8, eta=0.15),
    "xgboost, sâu 11": lambda: Boosted(max_depth=11, eta=0.15, min_child_weight=20),
}


def score(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float]:
    error = predicted - actual
    return {
        "mae": float(np.abs(error).mean()),
        "bias": float(error.mean()),  # âm nghĩa là đoán ngắn hơn thực tế
        "within_5_min": float((np.abs(error) <= 5).mean()),
    }


def is_better(new_mae: float, current_mae: float | None) -> bool:
    return current_mae is None or new_mae < current_mae * WORTH_CHANGING


def take(data: tuple[np.ndarray, np.ndarray], size: int | None) -> tuple[np.ndarray, np.ndarray]:
    if not size or size >= len(data[1]):
        return data
    rows = np.random.default_rng(0).choice(len(data[1]), size, replace=False)
    return data[0][rows], data[1][rows]


def train(
    sample: int | None = None,
    chosen: list[str] | None = None,
    folder: Path = registry.MODELS,
) -> dict:
    learn, tune, test = chosen or months()[-3:]
    centers = read_centers()
    older, newer = (take(read_trips(month, centers), sample) for month in (learn, tune))
    exam = read_trips(test, centers)

    mlflow.set_tracking_uri(f"sqlite:///{(folder.parent / 'mlflow.db').as_posix()}")
    mlflow.set_experiment("thời gian chuyến đi")

    def attempt(name: str, learned: str, fit: Callable, data: tuple, **exams) -> dict:
        """Học, chấm trên từng tháng trong ``exams`` và ghi lại vào MLflow."""
        with mlflow.start_run(run_name=name):
            started = time.perf_counter()
            model = fit(*data)
            result = {"seconds": time.perf_counter() - started}
            for part, (x, y) in exams.items():
                scores = score(y, model.predict(x))
                result |= {f"{part}_{key}": value for key, value in scores.items()}
            mlflow.log_params({"learn": learned, "test": test, "trips": len(data[1])})
            mlflow.log_params(getattr(model, "params", {}))
            mlflow.log_metrics(result)
        errors = "   ".join(f"{part} {result[f'{part}_mae']:.2f} phút" for part in exams)
        print(
            f"{name}, học từ {learned}: {errors}   lệch {result['test_bias']:+.2f}"
            f"   sai dưới 5 phút {result['test_within_5_min']:.1%}   {result['seconds']:.0f} giây",
            flush=True,
        )
        return result | {"model": model}

    print(f"tune là {tune}, test là {test}")
    results = {
        name: attempt(name, learn, create().fit, (*older, *newer), tune=newer, test=exam)
        for name, create in CANDIDATES.items()
    }
    # Chọn bằng tháng tune. Tháng test chỉ để báo kết quả, không được tham gia chọn.
    name = min(
        (n for n in results if n.startswith("xgboost")), key=lambda n: results[n]["tune_mae"]
    )
    final = attempt(name, tune, results[name]["model"].refit, newer, test=exam)

    version = f"{datetime.now(VN):%Y%m%d-%H%M%S}"
    info = {"version": version, "name": name, "trips": len(newer[1])}
    info |= {"learn": tune, "test": test, "mae": round(final["test_mae"], 3)}
    registry.save(Model(final["model"].booster, centers, read_names(), info), version, folder)

    champion = registry.current(folder)
    old = score(exam[1], champion.predict(exam[0]))["mae"] if champion else None
    changed = is_better(final["test_mae"], old)
    if changed:
        registry.promote(version, folder)
    before = f"{old:.2f} phút" if old else "chưa có"
    print(f"\nTrên {test}, mô hình đang dùng: {before}, mô hình mới: {final['test_mae']:.2f} phút")
    print("→ Thay bằng mô hình mới" if changed else "→ Giữ mô hình đang dùng")
    return {"version": version, "changed": changed, "old": old, "new": final["test_mae"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", type=int, help="chỉ dùng ngần này chuyến mỗi tháng để học")
    parser.add_argument("--months", nargs=3, metavar=("HỌC", "TUNE", "THI"))
    args = parser.parse_args()
    train(args.sample, args.months)
