from datetime import date

import pytest

from pipelines.parse import ParseError, parse
from tests.helpers import DIESEL, PETROL, page, row

TODAY = date(2026, 12, 28)


def test_reads_both_zones():
    rows = parse(page(row("Dầu hỏa 2-K"), PETROL, DIESEL), TODAY)
    day = date(2026, 12, 24)
    assert rows == [
        {"product": "E5 RON 92-II", "zone": 1, "day": day, "price": 17900},
        {"product": "E5 RON 92-II", "zone": 2, "day": day, "price": 18250},
        {"product": "DO 0,05S-II", "zone": 1, "day": day, "price": 22350},
        {"product": "DO 0,05S-II", "zone": 2, "day": day, "price": 22790},
    ]


@pytest.mark.parametrize("bad", ["0", "liên hệ", "179.00", "0.900", "900.000", "19.000"])
def test_rejects_bad_price(bad):
    # 19.000 đúng định dạng nhưng cao hơn giá vùng 2, tức là hai cột bị đảo.
    with pytest.raises(ParseError):
        parse(page(row("Xăng E5 RON 92-II", zone1=bad), DIESEL), TODAY)


@pytest.mark.parametrize("html", ["", "<p>Bảo trì</p>", page(PETROL), page(DIESEL)])
def test_rejects_missing_table_or_product(html):
    with pytest.raises(ParseError):
        parse(html, TODAY)


def test_rejects_future_or_mixed_days():
    tomorrow = page(PETROL, DIESEL).replace("24/12/2026", "29/12/2026")
    with pytest.raises(ParseError, match="tương lai"):
        parse(tomorrow, TODAY)
    with pytest.raises(ParseError, match="nhiều kỳ giá"):
        parse(page(PETROL, row("Dầu diesel 0,05S-II", day="17/12/2026")), TODAY)


def test_rejects_duplicate_row():
    with pytest.raises(ParseError, match="Trùng sản phẩm"):
        parse(page(PETROL, PETROL, DIESEL), TODAY)
