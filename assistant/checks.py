"""Kiểm tra bằng code những gì LLM viết ra, không nhờ LLM tự chấm bài của chính nó."""

import re

# Tham số nào của công cụ thì câu hỏi phải nhắc tới bằng từ nào.
MENTIONED_BY = {
    "province": r"\b(ở|tại|từ|tỉnh|thành phố|tp)\b",
    "round_trip": r"về|khứ hồi|hai chiều|2 chiều",
    "road": r"nội đô|đô thị|trong phố|đường phố|nội thành|ngoại thành|ngoại ô|quốc lộ|cao tốc"
    r"|nông thôn|đường quê|đường làng|đèo|núi|dốc",
    "traffic": r"thoáng|vắng|đông|kẹt|tắc",
    "people": r"người|khách",
    "load_kg": r"kg|ký|cân|tạ|tấn",
    "air_con": r"điều hò|điều hoà|máy lạnh",
}


def numbers(text: str) -> set[float]:
    """Mọi con số trong đoạn văn, viết kiểu Việt Nam: "17.900" là 17900 và "5,97" là 5.97."""
    found = set()
    for token in re.findall(r"\d+(?:[.,]\d+)*", text):
        token = re.sub(r"\.(?=\d{3}(?!\d))", "", token).replace(",", ".")
        # "3.1.2" là số mục chứ không phải một con số, tách rời từng phần.
        parts = [token] if token.count(".") <= 1 else token.split(".")
        found |= {float(part) for part in parts}
    return found


def unknown_numbers(answer: str, sources: list[str]) -> str:
    """Báo các con số không có trong nguồn, chuỗi rỗng nếu mọi số đều có thật."""
    invented = numbers(answer) - set().union(*map(numbers, sources))
    listed = ", ".join(f"{value:.12g}".replace(".", ",") for value in sorted(invented))
    return f"Số {listed} không có trong dữ liệu." if invented else ""


def rates(text: str) -> set[float]:
    """Các số được nói là số lít trên 100 km: "1,82 lít/100 km", "7,6 lít xăng mỗi 100 km"."""
    pattern = r"(\d+(?:[.,]\d+)*) ?lít(?:(?!lít)[^.,;\n]){0,30}?(?:/|mỗi|trên|cho) ?100 ?km"
    return set().union(*map(numbers, re.findall(pattern, text, re.IGNORECASE)))


def wrong_rate(answer: str, source: str) -> str:
    """Bắt lỗi lấy số lít của cả chuyến làm mức tiêu hao: số có thật nhưng nói sai ý nghĩa."""
    wrong = rates(answer) - rates(source)
    listed = ", ".join(f"{value:.12g}".replace(".", ",") for value in sorted(wrong))
    return f"{listed} lít không phải là mức tiêu hao trên 100 km." if wrong else ""


def word_pairs(text: str) -> set[tuple[str, str]]:
    words = re.findall(r"\w+", text.lower())
    return set(zip(words, words[1:], strict=False))


def parts_of(passage: str) -> list[str]:
    """Phần chữ của đoạn là một khối, còn mỗi dòng của bảng là một khối riêng."""
    lines = passage.splitlines()
    text = "\n".join(line for line in lines if not line.startswith("|"))
    return [text] + [f"{text}\n{line}" for line in lines if line.startswith("|")]


def find_quote(
    quote: str, passages: list[str], at_least: float = 0.7
) -> tuple[int, str] | tuple[None, None]:
    """Vị trí đoạn chứa câu trích và khối chữ khớp với nó, (None, None) nếu câu trích không có thật.

    So từng cặp từ liền nhau, vì mô hình nhỏ đôi khi chép sai một chữ hoặc bỏ bớt ở giữa. Riêng con
    số thì phải đúng hết, và mỗi dòng của bảng được so riêng: Qwen3 4B từng ghép điều kiện của dòng
    này với số tháng của dòng khác.
    """
    wanted, best, place = word_pairs(quote), 0.0, (None, None)
    for index, passage in enumerate(passages):
        for part in parts_of(passage):
            if wanted and numbers(quote) <= numbers(part):
                shared = len(wanted & word_pairs(part)) / len(wanted)
                if shared >= at_least and shared > best:
                    best, place = shared, (index, part)
    return place


def keep_mentioned(arguments: dict, question: str) -> dict:
    """Bỏ các tham số LLM tự nghĩ ra, để công cụ dùng giá trị mặc định.

    Hỏi "về quê, mỗi chiều 150 km", Qwen3 4B từng điền thêm 4 người, 500 kg và bật điều hòa.
    """

    def mentioned(name: str, value) -> bool:
        if name not in MENTIONED_BY or str(value).lower() in question.lower():
            return True
        return bool(re.search(MENTIONED_BY[name], question, re.IGNORECASE))

    return {name: value for name, value in arguments.items() if mentioned(name, value)}


def invented_distance(arguments: dict, question: str) -> str:
    """LLM phải chép số km trong câu hỏi, không tự nhân đôi hay cộng dồn."""
    km, written = arguments.get("km"), numbers(question)
    if not isinstance(km, int | float) or not written or km in written:
        return ""
    return f"Quãng đường {km:g} km không có trong câu hỏi, hãy chép đúng số km của một chiều"
