"""Đọc bảng giá từ HTML đã lưu. Dữ liệu sai thì báo lỗi, không đoán."""

import re
from datetime import date, datetime

from bs4 import BeautifulSoup

PRICE = re.compile(r"\d{1,3}\.\d{3}")


class ParseError(ValueError):
    """Trang không còn đúng định dạng hoặc giá không hợp lý."""


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def price(text: str) -> int:
    if not PRICE.fullmatch(text):
        raise ParseError(f"Giá sai định dạng: {text!r}")
    value = int(text.replace(".", ""))
    if not 1_000 <= value <= 150_000:
        raise ParseError(f"Giá ngoài phạm vi: {value}")
    return value


def parse(html: str, today: date) -> list[dict]:
    """Trả về mỗi dòng một sản phẩm ở một vùng: product, zone, day, price."""
    tables = BeautifulSoup(html, "html.parser").find_all("table")
    table = next(
        (t for t in tables if re.search("Vùng 1.*Vùng 2.*Hiệu lực", clean(t.get_text(" ")))), None
    )
    if table is None:
        raise ParseError("Không tìm thấy bảng giá")

    rows, days = {}, set()
    for tr in table.find_all("tr"):
        cells = [clean(cell.get_text(" ")) for cell in tr.find_all(["th", "td"])]
        if not cells or not re.match("(Xăng|Dầu diesel) ", cells[0], re.I):
            continue
        if len(cells) != 6:
            raise ParseError(f"Dòng có {len(cells)} cột thay vì 6: {cells[0]}")
        name, zone1, _, zone2, _, effective = cells
        product = re.sub("^Dầu diesel ", "DO ", re.sub("^Xăng ", "", name), flags=re.I)
        if product in rows:
            raise ParseError(f"Trùng sản phẩm: {product}")
        rows[product] = (price(zone1), price(zone2))
        if rows[product][1] < rows[product][0]:
            raise ParseError(f"Giá vùng 2 thấp hơn vùng 1: {product}")
        try:
            days.add(datetime.strptime(effective, "%d/%m/%Y").date())
        except ValueError as error:
            raise ParseError(f"Ngày sai định dạng: {effective!r}") from error

    if not any("RON" in p for p in rows) or not any(p.startswith("DO") for p in rows):
        raise ParseError("Bảng thiếu giá xăng hoặc dầu diesel")
    if len(days) != 1:
        raise ParseError(f"Bảng có nhiều kỳ giá: {sorted(days)}")
    day = days.pop()
    if day > today:
        raise ParseError(f"Kỳ giá ở tương lai: {day}")
    return [
        {"product": product, "zone": zone, "day": day, "price": value}
        for product, prices in rows.items()
        for zone, value in enumerate(prices, start=1)
    ]
