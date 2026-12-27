"""Lưu các bản mô hình và nhớ bản nào đang dùng. API chỉ cần file này để dự đoán.

data/models/<phiên bản>/   model.ubj, zones.json, info.json
data/models/current        tên phiên bản đang dùng
"""

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
import xgboost as xgb

from ml.features import NAMES, TYPES, build
from pipelines.config import ROOT

MODELS = ROOT / "data" / "models"


@dataclass
class Model:
    booster: xgb.Booster
    centers: np.ndarray
    names: dict[int, str]
    info: dict

    def predict(self, x: np.ndarray) -> np.ndarray:
        data = xgb.DMatrix(x, feature_names=NAMES, feature_types=TYPES, enable_categorical=True)
        return self.booster.predict(data)

    def minutes(self, pickup: int, dropoff: int, at: np.datetime64) -> float:
        return float(self.predict(build(pickup, dropoff, at, self.centers))[0])


def save(model: Model, version: str, folder: Path = MODELS) -> None:
    out = folder / version
    out.mkdir(parents=True, exist_ok=True)
    model.booster.save_model(out / "model.ubj")
    zones = {
        zone: {"name": name, "x": model.centers[zone, 0], "y": model.centers[zone, 1]}
        for zone, name in model.names.items()
        if not np.isnan(model.centers[zone, 0])
    }
    (out / "zones.json").write_text(json.dumps(zones, ensure_ascii=False, indent=1), "utf-8")
    (out / "info.json").write_text(json.dumps(model.info, ensure_ascii=False, indent=1), "utf-8")


def promote(version: str, folder: Path = MODELS) -> None:
    """Đổi bản đang dùng. os.replace là một bước duy nhất nên API không bao giờ đọc phải file dở."""
    draft = folder / "current.new"
    draft.write_text(version, "utf-8")
    os.replace(draft, folder / "current")


def current(folder: Path = MODELS) -> Model | None:
    """Bản đang dùng, None nếu chưa huấn luyện lần nào."""
    pointer = folder / "current"
    return load(folder / pointer.read_text("utf-8").strip()) if pointer.exists() else None


@lru_cache(maxsize=2)
def load(path: Path) -> Model:
    zones = json.loads((path / "zones.json").read_text("utf-8"))
    centers = np.full((266, 2), np.nan)
    for zone, place in zones.items():
        centers[int(zone)] = place["x"], place["y"]
    booster = xgb.Booster(model_file=path / "model.ubj")
    names = {int(zone): place["name"] for zone, place in zones.items()}
    return Model(booster, centers, names, json.loads((path / "info.json").read_text("utf-8")))
