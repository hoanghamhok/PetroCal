"""Đọc tài liệu PDF và HTML, chia thành đoạn ngắn có ghi số trang và tên mục."""

import re
import unicodedata
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, replace
from pathlib import Path

import pdfplumber
from bs4 import BeautifulSoup

# Khoảng 350 token. Đủ trọn một khoản của thông tư, mà năm đoạn vẫn vừa ngữ cảnh của LLM.
MAX_CHARS = 1100
HEADING = re.compile(r"^(Điều \d+\. .+|Phụ lục [IVXL]+)$")
# Chỗ cắt hợp lý: khoản "1." và điểm "a)", hoặc dòng bảng.
ITEM = re.compile(r"^(\d+\.|\d+\.\d+|[a-zđ]\)|-|\|)\s")
PART, CLAUSE = re.compile(r"^[IVX]+\.\s"), re.compile(r"^\d+\.\s")
POINT = re.compile(r"^[a-zđ]\)\s")


@dataclass
class Line:
    text: str
    page: int | None
    group: str = ""  # tên nhóm, chỉ có ở dòng của bảng chia nhóm
    intro: str = ""  # lời dẫn của mục và của khoản chứa dòng này


@dataclass
class Chunk:
    section: str
    page: int | None
    text: str
    # Lời dẫn của mục và của khoản, khi đoạn bắt đầu ở giữa. Thiếu câu "trừ các trường hợp sau:" là
    # hiểu ngược. Để riêng vì gộp vào phần tính vector thì tìm kiếm kém đi.
    intro: str = ""


class TableReader:
    """Biến mỗi dòng bảng thành một câu mang theo tên cột và tên nhóm, để tách ra vẫn hiểu được."""

    def __init__(self) -> None:
        self.header: list[str] = []
        self.group = ""

    def lines(self, rows: list[list[str | None]], continued: bool) -> Iterator[str]:
        body = [[re.sub(r"\s+", " ", cell or "").strip() for cell in row] for row in rows]
        # Bảng dài sang trang sau không in lại tiêu đề, nên dùng tiếp của trang trước.
        if not (continued and len(self.header) == len(body[0])):
            self.header, self.group, body = body[0], "", body[1:]
            # Tiêu đề có thể gồm hai tầng: "Chu kỳ (tháng)" rồi "Chu kỳ đầu", "Chu kỳ định kỳ".
            while body and not body[0][0]:
                upper = [text or self.header[i - 1] for i, text in enumerate(self.header)]
                pairs = zip(upper, body.pop(0), strict=True)
                self.header = [f"{a} – {b}" if b else a for a, b in pairs]
        for row in body:
            # Dòng nhóm: "2. Ô tô chở người có kinh doanh vận tải". Có nhóm mang luôn số liệu.
            if row[0] and (not any(row[1:]) or re.match(r"\d+\.\s", row[0])):
                self.group = re.sub(r"^\d+\.\s*", "", row[0])
            pairs = zip(self.header[1:], row[1:], strict=True)
            cells = [f"{name}: {cell}" if name else cell for name, cell in pairs if cell]
            if cells:
                yield "| " + "; ".join([self.group, *cells] if self.group else cells)


def pdf_lines(path: Path) -> Iterator[Line]:
    reader, reached_bottom = TableReader(), False
    with pdfplumber.open(path) as pdf:
        for number, page in enumerate(pdf.pages, start=1):
            top = 0.0
            for table in sorted(page.find_tables(), key=lambda t: t.bbox[1]):
                rows = table.extract()
                # Khung có một ô thường là khung trang trí của biểu mẫu, đọc như văn bản thường.
                if len(rows) < 2 or len(rows[0]) < 2 or table.bbox[1] < top:
                    continue
                above = list(text_lines(page, top, table.bbox[1], number))
                yield from above
                continued = reached_bottom and top == 0 and not above
                for text in reader.lines(rows, continued):
                    yield Line(text, number, reader.group)
                top = table.bbox[3]
            below = list(text_lines(page, top, page.height, number))
            yield from below
            reached_bottom = top > 0 and not below


def text_lines(page, top: float, bottom: float, number: int) -> Iterator[Line]:
    if bottom - top < 5:
        return
    text = page.crop((0, top, page.width, bottom), strict=False).extract_text() or ""
    for line in text.splitlines():
        # Bỏ số trang đứng một mình.
        if line.strip() and not line.strip().isdigit():
            yield Line(line.strip(), number)


def html_lines(path: Path) -> Iterator[Line]:
    article = BeautifulSoup(path.read_bytes(), "html.parser").select_one("div.article-content")
    if article is None:
        raise ValueError(f"{path.name}: không tìm thấy nội dung bài viết")
    for block in article.find_all(["p", "li", "h2", "h3"]):
        text = re.sub(r"\s+", " ", block.get_text(" ")).strip()
        # "(1)Về giá xăng: … (2)Về giá dầu: …" nằm liền một câu dài, xuống dòng cho dễ đọc.
        text = re.sub(r"(?<=[:;.])\s*(?=\(\d\)\s?[A-ZĐ])", "\n", text)
        if text:
            yield Line(text, None)


def add_intros(lines: Iterable[Line]) -> Iterator[Line]:
    """Ghi vào mỗi dòng những lời dẫn nó thuộc về: của cả mục, rồi của khoản."""

    def lead(texts: list[str]) -> str:
        if not texts or not texts[-1].endswith(":"):
            return ""
        text = " ".join(texts)
        # Lời dẫn dài thì chỉ giữ câu cuối, là câu có dấu hai chấm.
        return text if len(text) <= 500 else re.split(r"(?<=\.)\s", text)[-1]

    above, clause, in_points = [], [], False
    for line in lines:
        if HEADING.match(line.text) or PART.match(line.text) or line.group:
            above, clause, in_points = [], [], False
        elif CLAUSE.match(line.text):
            clause, in_points = [line.text], False
        elif clause and POINT.match(line.text):
            in_points = True
        elif not in_points:
            (clause or above).append(line.text)
        intros = [lead(above) if clause else "", lead(clause) if in_points else ""]
        yield replace(line, intro="\n".join(filter(None, intros)))


def split(lines: Iterable[Line], title: str) -> Iterator[Chunk]:
    """Gom các dòng thành đoạn không quá MAX_CHARS, không gộp hai mục khác nhau."""
    section, buffer = title, []
    naming = False

    def flush() -> Iterator[Chunk]:
        if buffer:
            first, text = buffer[0], "\n".join(line.text for line in buffer)
            yield Chunk(section, first.page, text, first.intro)
            buffer.clear()

    for line in add_intros(lines):
        if HEADING.match(line.text):
            yield from flush()
            section = line.text
            naming = section.startswith("Phụ lục")
            continue
        # Tên phụ lục in hoa, nằm ở các dòng ngay sau số phụ lục.
        if naming and line.text.isupper():
            section += f" {line.text.capitalize()}"
            continue
        naming = False
        size = sum(len(item.text) + 1 for item in buffer)
        # Gần đầy thì cắt ở đầu một khoản. Đầy hẳn thì cắt luôn. Mỗi nhóm của bảng là một đoạn.
        new_item = ITEM.match(line.text) and not line.text.startswith("|")
        new_group = buffer and line.group != buffer[-1].group
        if size + len(line.text) > MAX_CHARS or new_group or (size > MAX_CHARS * 0.6 and new_item):
            yield from flush()
        buffer.append(line)
    yield from flush()


def read(path: Path, title: str) -> list[Chunk]:
    lines = pdf_lines(path) if path.suffix == ".pdf" else html_lines(path)
    # Có trang web viết "ề" thành ba ký tự rời. Gộp lại để cùng một chữ luôn giống nhau.
    joined = (replace(line, text=unicodedata.normalize("NFC", line.text)) for line in lines)
    return list(split(joined, title))
