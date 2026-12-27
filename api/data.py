"""Các truy vấn của API. Kết nối bằng mart_reader nên chỉ đọc được bảng đã qua kiểm tra của dbt."""

import re
import unicodedata

import psycopg
from psycopg.rows import dict_row

# Cách gọi tắt hay gặp, giống bảng aliases trong lib/catalogue.ts.
ALIASES = {"ab": "airblade", "ex": "exciter", "shm": "shmode", "lc": "landcruiser"}
ALIASES |= {"mec": "mercedesbenz", "merc": "mercedesbenz"}
# Có thêm các chữ này là dòng xe khác: Innova Cross không phải Innova, SH Mode không phải SH.
OTHER_LINES = ("cross", "mode", "prado")
CITIES = {"hcm": "tphochiminh", "tphcm": "tphochiminh", "saigon": "tphochiminh"}
CITIES |= {"hochiminh": "tphochiminh", "thanhphohochiminh": "tphochiminh"}


def key(text: str) -> str:
    """Bỏ dấu, khoảng trắng và ký tự đặc biệt: "TP. Hồ Chí Minh" thành "tphochiminh"."""
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return re.sub(r"[^a-z0-9]", "", text)


def word_start(word: str) -> str:
    """Biểu thức tìm ``word`` ở đầu một từ trong tên xe, viết liền hay viết cách đều được.

    "cx5" khớp "cx 5", "sh" khớp "sh125i" và "shadow", nhưng "win" không khớp "twin".
    """
    return f"(?<!{same_kind(word[0])})" + " ?".join(word)


def whole_word(word: str) -> str:
    """Như trên nhưng phải hết từ: "sh" không khớp "shadow", "cx3" không khớp "cx 30"."""
    return word_start(word) + f"(?!{same_kind(word[-1])})"


def same_kind(char: str) -> str:
    return "[0-9]" if char.isdigit() else "[a-z]"


def find_vehicles(
    conn: psycopg.Connection, query: str, fuel: str | None = None, limit: int = 5
) -> list[dict]:
    """Xe hợp với câu tìm kiếm nhất. Ưu tiên đúng tên, có mức tiêu hao, rồi đúng năm.

    Đúng tên đứng trước cả mức tiêu hao, vì thà báo xe chưa có số liệu còn hơn tính nhầm xe khác:
    "Carnival" là Kia Carnival chứ không phải Honda Monkey bản Carnival, "Win" không phải "Twin".
    """
    query = re.sub(r"\b(ab|ex)(1\d\d)\b", r"\1 \2", query.lower())  # "AB160" là "ab 160"
    words = [ALIASES.get(word, word) for word in map(key, query.split()) if word]
    years = [word for word in words if re.fullmatch(r"(19[89]|20[0-3])\d", word)]
    # Peugeot 2008 là tên xe, không phải Peugeot đời 2008.
    model = "SELECT 1 FROM marts.dim_vehicle WHERE brand_key || model_key = %s LIMIT 1"
    if years and conn.execute(model, ["".join(words)]).fetchone():
        years = []
    names = [word for word in words if word not in years]
    if not names:
        return []
    sql = """
        WITH found AS (
            SELECT *,
                   name_words ~ %(named)s OR model_words ~ %(named)s AS named,
                   name_words ~ %(whole)s OR name_words ~ ALL (%(each_whole)s) AS whole
            FROM marts.dim_vehicle
            WHERE search_key LIKE ALL (%(words)s)
              AND (name_words ~ %(start)s OR name_words ~ ALL (%(each_start)s))
              AND fuel = coalesce(%(fuel)s, fuel)
        )
        SELECT vehicle_id, name, kind, brand, model, year, fuel, engine_cc,
               combined_rate, urban_rate, extra_rate, source
        FROM found
        ORDER BY (brand IN (SELECT brand FROM found WHERE named)) DESC,
                 whole DESC,
                 has_rate DESC,
                 named DESC,
                 search_key LIKE ANY (%(other_lines)s),
                 (year = %(year)s) DESC NULLS LAST,
                 (model_key = %(name)s OR brand_key || model_key = %(name)s) DESC,
                 abs(year - %(year)s) NULLS LAST,
                 year DESC NULLS LAST,
                 name
        LIMIT %(limit)s"""
    name = "".join(names)
    values = {
        "words": [f"%{word}%" for word in names],
        "name": name,
        "named": "^" + whole_word(name),
        "whole": whole_word(name),
        "each_whole": [whole_word(word) for word in names],
        "start": word_start(name),
        "each_start": [word_start(word) for word in names],
        "other_lines": [f"%{word}%" for word in OTHER_LINES if word not in name],
        "year": int(years[0]) if years else None,
        "fuel": fuel,
        "limit": limit,
    }
    return conn.cursor(row_factory=dict_row).execute(sql, values).fetchall()


def find_region(conn: psycopg.Connection, province: str) -> dict:
    """Các vùng giá của một tỉnh. Tỉnh có cả hai vùng thì trả về cả hai."""
    wanted = key(province).removeprefix("tinh")
    wanted = CITIES.get(wanted, wanted)
    rows = conn.execute("SELECT zone, provinces FROM marts.dim_region ORDER BY zone").fetchall()
    names = {key(name): name for _, provinces in rows for name in provinces}
    # "Thành phố Đà Nẵng" và "Đà Nẵng" là một.
    match = names.get(wanted) or names.get(wanted.removeprefix("thanhpho").removeprefix("tp"))
    if match is None:
        known = ", ".join(sorted(names.values()))
        raise LookupError(f"Không có tỉnh “{province}”. Các tỉnh: {known}")
    return {"province": match, "zones": [zone for zone, provinces in rows if match in provinces]}


def provinces_in(conn: psycopg.Connection, text: str) -> list[str]:
    """Các tỉnh được nhắc tên trong một câu."""
    names = conn.execute("SELECT DISTINCT unnest(provinces) FROM marts.dim_region").fetchall()
    text = unicodedata.normalize("NFC", text)
    return [name for (name,) in names if re.search(rf"\b{re.escape(name)}\b", text, re.IGNORECASE)]


def latest_prices(conn: psycopg.Connection) -> list[dict]:
    sql = """
        SELECT f.product, p.fuel, f.zone, f.price, f.change, f.day
        FROM marts.fact_fuel_price AS f
        JOIN marts.dim_product AS p USING (product)
        WHERE f.valid_until IS NULL
        ORDER BY f.product, f.zone"""
    return conn.cursor(row_factory=dict_row).execute(sql).fetchall()
