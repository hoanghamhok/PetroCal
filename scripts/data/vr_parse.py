"""Trích dung tích xi lanh từ văn bản Mẫu số 03 (.tmp/vrtext) và kiểm chứng.

Chạy từ thư mục gốc dự án:
    python scripts/data/vr_parse.py

Dung tích lấy từ trang 1 (mục 2.3.2). Nhãn năng lượng ở trang sau có thể là nhãn mẫu
của xe khác (gặp ở tài liệu Honda), nên chỉ dùng để đối chiếu, trừ khi mức tiêu hao
in trên nhãn khớp chính xe đó. Một dung tích được nhận khi có ít nhất một bằng chứng:
- mức tiêu hao trong tài liệu khớp mức `combined` đã có trong danh mục,
- dung tích trên nhãn trùng dung tích ở trang 1,
- tên thương mại chứa một số gần dung tích (lệch dưới 15%).
Nếu tên chứa đúng một số trong 50-1300 thì dung tích không được lệch quá 25%.
Ghi .tmp/vrcc.json và in thống kê, kể cả độ khớp với các dung tích đã xác minh trước đó.
"""
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

catalog = {v["id"]: v for v in json.loads(Path("prisma/catalog.json").read_text("utf-8"))}
enrichment = json.loads(Path("prisma/enrichment.json").read_text("utf-8"))
known = {u["id"]: u["cc"] for u in enrichment["updates"] if u["id"].startswith("vr-") and "cc" in u}

# Dòng có dấu chấm dẫn: OCR có thể đọc "....108,2 cm3" thành "....108,.2 cm3".
CC = re.compile(r"(?<!\d)(?<!\d[.,])(\d{2,4}(?:[.,]{1,2}\d{1,3})?)\s*(?:c\s*m|cc\b)", re.I)
# Số đứng ngay trước "/100" hoặc "lít", để không nhầm với số mục như "1.6.".
RATE = re.compile(
    r"(?<![\d.,])(\d{1,2})[.,](\d{1,5})(?=\s*[l1I|]?\s*/\s*100|\D{0,15}(?:/\s*100|lit))", re.I
)


def plain(s: str) -> str:
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if not unicodedata.combining(c))


def displacements(text: str):
    values = (float(re.sub(r"[.,]{1,2}", ".", m)) for m in CC.findall(text))
    return [x for x in values if 45 <= x <= 1900]


def clusters(values):
    groups = []
    for x in sorted(values):
        if groups and abs(x - groups[-1][-1]) <= 0.6:
            groups[-1].append(x)
        else:
            groups.append([x])
    return sorted(groups, key=len, reverse=True)


def rate_found(text: str, target: float | None) -> bool:
    if not target:
        return False
    for whole, frac in RATE.findall(text):
        x = float(whole + "." + frac)
        # OCR thường đọc "l/100" thành "1/100": 2.194l -> 2.1941.
        y = float(whole + "." + frac[:-1]) if len(frac) > 3 else x
        if abs(x - target) <= 0.002 or abs(y - target) <= 0.002:
            return True
    return False


def pick(group):
    # Giá trị xuất hiện nhiều nhất, ưu tiên số có phần thập phân (đọc đủ hơn).
    return max(Counter(group).most_common(), key=lambda kv: (kv[1], kv[0] % 1 != 0))[0]


def name_hint(v):
    nums = [int(n) for n in re.findall(r"(?<!\d)(\d{2,4})(?!\d)", v["model"]) if 50 <= int(n) <= 1300]
    return nums[0] if len(nums) == 1 else None


def name_gap(cc, hint):
    # Số trong tên có thể là cc, cc/10 (T120 = 1200 cc) hoặc inch khối (Breakout 114).
    return min(abs(cc - h) / h for h in (hint, hint * 10, hint * 16.387))


result, reasons = {}, Counter()
agree = disagree = 0
files = sorted(Path(".tmp/vrtext").glob("*.json"))
for f in files:
    d = json.loads(f.read_text("utf-8"))
    v = catalog.get(d["id"])
    if not v:
        continue
    first = plain(d["pages"][0])
    rest = plain(" ".join(d["pages"][1:]))
    section = clusters(displacements(first))
    label = clusters(displacements(rest))
    label_rate = rate_found(rest, v["combined"])
    any_rate = label_rate or rate_found(first, v["combined"])
    hint = name_hint(v)
    if not section:
        # Không đọc được trang 1: chỉ tin nhãn khi nhãn in đúng mức tiêu hao của xe này.
        if len(label) == 1 and label_rate:
            cc, evidence = pick(label[0]), ["labelRate"]
        else:
            reasons["noDisplacement" if not label else "uncorroborated"] += 1
            continue
    elif len(section) > 1:
        reasons["ambiguous"] += 1
        continue
    else:
        cc = pick(section[0])
        evidence = []
        if any_rate:
            evidence.append("rate")
        if any(abs(pick(g) - cc) <= 0.6 for g in label):
            evidence.append("label")
        if hint and name_gap(cc, hint) < 0.15:
            evidence.append("name")
        if not evidence:
            reasons["uncorroborated"] += 1
            continue
    # Tên lệch xa: chỉ giữ khi hai lần đọc độc lập (trang 1 và nhãn) cho cùng một số.
    if hint and name_gap(cc, hint) > 0.25 and "label" not in evidence:
        reasons["nameMismatch"] += 1
        continue
    if d["id"] in known:
        if abs(known[d["id"]] - cc) <= 0.6:
            agree += 1
        else:
            disagree += 1
            print("disagree", d["id"], v["model"], known[d["id"]], cc, evidence)
    result[d["id"]] = {"cc": cc, "evidence": evidence, "ocr": d["ocr"]}

Path(".tmp/vrcc.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), "utf-8")
print({"documents": len(files), "accepted": len(result), **reasons})
print({"newDisplacements": sum(1 for k in result if k not in known), "agreeWithVerified": agree, "disagree": disagree})
print(Counter("+".join(r["evidence"]) for r in result.values()))
