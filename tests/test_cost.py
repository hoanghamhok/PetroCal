import json

import pytest

from api.cost import base_rate, trip_cost
from pipelines.config import ROOT

CASES = json.loads((ROOT / "tests/cost_cases.json").read_text("utf-8"))


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_same_result_as_the_app(case):
    assert trip_cost(**case["input"]) == pytest.approx(case["expected"], rel=1e-9)


def test_rate_follows_the_road():
    vehicle = {"urban_rate": 7.6, "extra_rate": 4.84, "combined_rate": 5.8}
    assert base_rate(vehicle, "Nội đô") == 7.6
    assert base_rate(vehicle, "Cao tốc") == 4.84
    assert base_rate(vehicle, "Đèo núi") == 5.8
    # Xe chỉ có mức kết hợp thì dùng mức đó cho mọi loại đường.
    assert base_rate({**vehicle, "urban_rate": None}, "Nội đô") == 5.8
