"""Đặc trưng, ba mô hình và quy tắc thay mô hình, trên dữ liệu nhỏ tự tạo."""

import numpy as np
import pytest

from ml import registry, train
from ml.drift import psi
from ml.features import HOUR, KM, WEEKDAY, build
from ml.models import Boosted, Linear, RouteMedian
from ml.registry import Model

CENTERS = np.full((266, 2), np.nan)
CENTERS[1:5] = [[0, 0], [3, 4], [6, 8], [10, 0]]


def trips(size=4000, seed=0, slower=1.0):
    """Đi 3 phút mỗi km, giờ cao điểm lâu gấp đôi."""
    random = np.random.default_rng(seed)
    pickup, dropoff = random.integers(1, 5, (2, size))
    at = np.datetime64("2026-08-01T00:00:00") + random.integers(0, 28 * 86400, size)
    x = build(pickup, dropoff, at, CENTERS)
    rush = (x[:, HOUR] >= 16) & (x[:, HOUR] < 19)
    y = (2 + 3 * x[:, KM]) * np.where(rush, 2, 1) * random.lognormal(0, 0.1, size) * slower
    return x, y.astype(np.float32)


def test_features_are_known_before_the_trip():
    x = build(1, 2, np.datetime64("2026-10-15T17:30:00"), CENTERS)[0]
    assert (x[HOUR], x[WEEKDAY], x[KM]) == (17.5, 3, 5)  # 15/10/2026 là thứ Năm


def test_route_median():
    x = build([1, 1, 1, 1, 2], [2, 2, 2, 2, 1], np.datetime64("2026-08-01"), CENTERS)
    model = RouteMedian().fit(x, np.array([10, 30, 20, 100, 7], dtype=np.float32))
    unseen = build(3, 4, np.datetime64("2026-08-01"), CENTERS)
    assert model.predict(np.vstack([x[:1], x[-1:], unseen])).tolist() == [25, 7, 20]


@pytest.mark.parametrize("model", [Linear(), Boosted(max_depth=4)])
def test_models_learn_rush_hour(model):
    x, y = trips()
    x_test, y_test = trips(seed=2)
    baseline = train.score(y_test, RouteMedian().fit(x, y).predict(x_test))["mae"]
    learned = train.score(y_test, model.fit(x, y, *trips(seed=1)).predict(x_test))["mae"]
    assert learned < baseline * 0.7


def test_saved_model_predicts_the_same(tmp_path):
    x, y = trips()
    booster = Boosted(max_depth=3).fit(x, y, *trips(seed=1)).booster
    model = Model(booster, CENTERS, {1: "A", 2: "B"}, {"mae": 1.5})
    registry.save(model, "v1", tmp_path)
    assert registry.current(tmp_path) is None
    registry.promote("v1", tmp_path)
    loaded, at = registry.current(tmp_path), np.datetime64("2026-08-05T17:00")
    assert loaded.minutes(1, 2, at) == model.minutes(1, 2, at)
    assert (loaded.names, loaded.info) == ({1: "A", 2: "B"}, {"mae": 1.5})


@pytest.fixture
def lake(monkeypatch):
    """Ba tháng dữ liệu giả. Từ tháng 9 đường đông hơn nên chuyến nào cũng lâu gấp rưỡi."""
    data = {
        "2026-08": trips(),
        "2026-09": trips(seed=1, slower=1.5),
        "2026-10": trips(seed=2, slower=1.5),
    }
    monkeypatch.setattr(train, "months", lambda: sorted(data))
    monkeypatch.setattr(train, "read_centers", lambda: CENTERS)
    monkeypatch.setattr(train, "read_names", lambda: dict.fromkeys(range(1, 5), "Khu"))
    monkeypatch.setattr(train, "read_trips", lambda month, _: data[month])
    return data


def test_the_served_model_learned_from_the_newest_month(lake, tmp_path):
    result = train.train(folder=tmp_path / "models")
    x, y = lake["2026-10"]
    from_august = Boosted(max_depth=8).fit(*lake["2026-08"], *lake["2026-09"])
    assert registry.current(tmp_path / "models").info["learn"] == "2026-09"
    assert result["new"] < train.score(y, from_august.predict(x))["mae"] / 2


def test_replaces_the_model_only_when_the_new_one_is_better(lake, tmp_path):
    folder = tmp_path / "models"
    weak = train.train(sample=60, folder=folder)
    assert weak["changed"] and weak["old"] is None
    good = train.train(folder=folder)
    assert good["changed"] and good["new"] < weak["new"]
    again = train.train(folder=folder)
    assert not again["changed"]
    assert registry.current(folder).info["version"] == good["version"]


def test_psi_notices_a_shift():
    before, after = trips()[1], trips(seed=3)[1]
    assert psi(before, after) < 0.02
    assert psi(before, trips(seed=3, slower=1.5)[1]) > 0.1
    assert psi(np.array([1, 1, 2, 2]), np.array([1, 2, 2, 2]), category=True) == pytest.approx(
        0.25 * np.log(2) + 0.25 * np.log(1.5), abs=1e-3
    )
