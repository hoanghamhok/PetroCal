from datetime import date

import pytest

from pipelines.parse import ParseError, parse

TODAY = date(2026, 12, 28)


def row(name, zone1="17.900", zone2="18.250", day="24/12/2026"):
    cells = (name, zone1, "▲ 560", zone2, "▲ 570", day)
    return "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"


def page(*rows):
    header = "<tr><th>Mặt hàng</th><th>Vùng 1</th><th>Vùng 2</th><th>Hiệu lực từ</th></tr>"
    return f"<h1>Giá xăng</h1><table>{header}{''.join(rows)}</table>"


PETROL = row("Xăng E5 RON 92-II")
DIESEL = row("Dầu diesel 0,05S-II", "22.350", "22.790")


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
