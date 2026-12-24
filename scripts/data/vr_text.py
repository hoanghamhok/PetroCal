"""Lấy văn bản từ bản công khai mức tiêu thụ nhiên liệu (Mẫu số 03) của Cục Đăng kiểm.

Chạy từ thư mục gốc dự án:
    python scripts/data/vr_text.py <shard> <shards>

Đọc .tmp/vrlinks.json, chỉ xử lý xe máy `vr-` trong prisma/catalog.json.
Ghi .tmp/vrtext/<id>.json gồm văn bản từng trang (lớp chữ của PDF, nếu không có thì OCR).
Không lưu PDF. Dừng khi máy chủ trả 403/429. Nghỉ 0,5 giây giữa hai lần tải.
"""
import json
import re
import sys
import time
from pathlib import Path

import pymupdf
import requests

shard, shards = int(sys.argv[1]), int(sys.argv[2])
out = Path(".tmp/vrtext")
out.mkdir(parents=True, exist_ok=True)
links = json.loads(Path(".tmp/vrlinks.json").read_text("utf-8"))
rows = [
    v
    for v in json.loads(Path("prisma/catalog.json").read_text("utf-8"))
    if v["id"].startswith("vr-") and v["kind"] == "bike" and v["id"] in links
]
# Xe chưa có dung tích trước, để dừng giữa chừng vẫn có ích.
rows.sort(key=lambda v: (v["cc"] is not None, int(v["id"][3:])))
rows = rows[shard::shards]
ocr = None
CC = re.compile(r"\d{2,4}(?:[.,]{1,2}\d{1,3})?\s*(?:c\s*m|cc\b)", re.I)
RATE = re.compile(r"\d{1,2}[.,]\d{1,5}(?=\s*[l1I|]?\s*/\s*100|\D{0,15}(?:/\s*100|lit))", re.I)


class Page:
    """Dò dòng một lần, nhận dạng từng dòng khi cần. Nhận dạng chiếm phần lớn thời gian."""

    def __init__(self, page):
        img = ocr.load_img(page.get_pixmap(dpi=120).tobytes("png"))
        img, _, _ = ocr.preprocess(img)
        img, _ = ocr.maybe_add_letterbox(img, {"preprocess": {"ratio_h": 1, "ratio_w": 1}})
        boxes, _ = ocr.auto_text_det(img)
        self.boxes = [] if boxes is None else list(boxes)
        self.height = img.shape[0]
        self.crops = ocr.get_crop_img_list(img, self.boxes) if self.boxes else []
        self.text: dict[int, str] = {}

    def read(self, lo=0.0, hi=1.0):
        h = self.height
        todo = [
            i
            for i, b in enumerate(self.boxes)
            if i not in self.text and lo <= (b[:, 1].mean() / h) < hi
        ]
        if todo:
            result, _ = ocr.text_rec([self.crops[i] for i in todo])
            # Giữ cả dòng điểm thấp: vr_parse.py kiểm chứng chéo trước khi nhận số.
            for i, item in zip(todo, result):
                self.text[i] = item[0]
        return self

    def joined(self):
        return " ".join(self.text[i] for i in sorted(self.text))


def ocr_document(pages):
    # Mục 2.3.2 (dung tích) thường ở 38-70% chiều cao trang 1; mục 3.2 (mức tiêu hao)
    # ở cuối trang 1 hoặc đầu trang 2. Nhãn ở trang 2 có thể là nhãn mẫu của xe khác.
    first = Page(pages[0]).read(0.38, 0.70)
    if not CC.search(first.joined()):
        first.read()
    first.read(0.80, 1.0)
    texts = [first.joined()]
    if len(pages) > 1 and not RATE.search(texts[0]):
        second = Page(pages[1]).read(0.0, 0.45)
        if not RATE.search(second.joined()):
            second.read()
        texts.append(second.joined())
    return texts


session = requests.Session()
done = failed = scanned = 0
for v in rows:
    target = out / (v["id"] + ".json")
    if target.exists():
        continue
    try:
        r = session.get(links[v["id"]], timeout=20)
        if r.status_code in (403, 429):
            print("STOP", r.status_code, v["id"], flush=True)
            break
        if r.status_code != 200 or len(r.content) > 15_000_000:
            failed += 1
            continue
        with pymupdf.open(stream=r.content, filetype="pdf") as pdf:
            pages = list(pdf)[:3]
            texts = [p.get_text() for p in pages]
            used_ocr = sum(len(t.strip()) for t in texts) < 200
            if used_ocr:
                if ocr is None:
                    from rapidocr_onnxruntime import RapidOCR

                    # 4 tiến trình × 3 luồng, tránh tranh CPU.
                    ocr = RapidOCR(intra_op_num_threads=3, use_cls=False)

                texts = ocr_document(pages)
                scanned += 1
        target.write_text(
            json.dumps(
                {"id": v["id"], "url": links[v["id"]], "ocr": used_ocr, "pages": texts},
                ensure_ascii=False,
            ),
            "utf-8",
        )
        done += 1
        if done % 25 == 0:
            print(time.strftime("%H:%M:%S"), {"done": done, "ocr": scanned, "failed": failed}, flush=True)
    except Exception as e:  # noqa: BLE001
        failed += 1
        print("ERR", v["id"], type(e).__name__, flush=True)
    finally:
        time.sleep(0.5)
print("END", {"shard": shard, "done": done, "ocr": scanned, "failed": failed}, flush=True)
