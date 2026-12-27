"""Đường đi của luồng LangGraph và bước kiểm tra, dùng LLM giả."""

import pytest

from assistant import graph
from assistant.agent import REFUSAL
from assistant.checks import find_quote, keep_mentioned, numbers, unknown_numbers, wrong_rate
from assistant.graph import NOT_FOUND, Route
from assistant.tools import Result

NO_TOKENS = {"tokens_in": 1, "tokens_out": 1}
PASSAGES = [
    "1. Xe được miễn kiểm định lần đầu.",
    "Thời gian sản xuất trên 20 năm; Chu kỳ định kỳ (2): 06",
]
GOOD = "Trích: Chu kỳ định kỳ (2): 06\nGiải thích: Đúng loại xe.\nTrả lời: 6 tháng một lần"


@pytest.fixture
def play(monkeypatch, mart):
    """Đóng vai LLM: phân loại, chọn công cụ, rồi trả lần lượt từng câu trả lời."""

    def play(kind, drafts=(), calls=(), question="Câu hỏi", score=0.7):
        drafts, calls, asked = iter(drafts), iter(calls), []

        def say(system, question):
            asked.append(question)
            return next(drafts), NO_TOKENS

        content = [{"đoạn": n, "nguồn": "TT 30", "nội dung": p} for n, p in enumerate(PASSAGES, 1)]
        sources = [{"title": "TT 30", "page": page} for page in (6, 55)]
        found = Result(content, sources, score=score)
        real = graph.run
        monkeypatch.setattr(graph, "fill", lambda *_: (Route(kind=kind), NO_TOKENS))
        monkeypatch.setattr(graph, "say", say)
        monkeypatch.setattr(graph, "call_tool", lambda *_: (next(calls), NO_TOKENS))
        monkeypatch.setattr(
            graph, "run", lambda *a: found if a[1] == "search_documents" else real(*a)
        )
        return graph.ask(mart, question), asked

    return play


def trip(vehicle, km=300, **more):
    return {"vehicle": vehicle, "km": km} | more


def test_right_numbers_are_sent(play):
    answer, _ = play("chi_phi", ["Hết 106.863 đ."], [trip("Air Blade 2019")])
    assert (answer.text, answer.refused) == ("Hết 106.863 đ.", False)
    assert len(answer.sources) == 2


@pytest.mark.parametrize(
    ("draft", "reason"),
    [
        ("Hết 106.863 đ, tức khoảng 110.000 đ.", "Số 110000 không có trong dữ liệu"),
        ("Xe đi được 300 km.", "Phải nói tổng tiền là 106.863 đ"),
        ("Tốn 5,97 lít mỗi 100 km, hết 106.863 đ.", "5,97 lít không phải là mức tiêu hao"),
    ],
)
def test_wrong_answer_is_sent_back_once(play, draft, reason):
    answer, asked = play("chi_phi", [draft, "Hết 106.863 đ."], [trip("Air Blade 2019")])
    assert answer.text == "Hết 106.863 đ."
    assert reason in asked[-1]


def test_refuses_when_the_number_is_still_invented(play):
    answer, _ = play("chi_phi", ["110.000 đ", "120.000 đ"], [trip("Air Blade 2019")])
    assert (answer.text, answer.refused, answer.sources) == (REFUSAL, True, [])


@pytest.mark.parametrize("second_try", [trip("Thunderbolt 900"), None])
def test_tells_the_user_which_vehicle_is_missing(play, second_try):
    answer, _ = play("chi_phi", calls=[trip("Thunderbolt 900"), second_try])
    assert answer.refused
    assert answer.text == f"{REFUSAL} Không tìm thấy xe “Thunderbolt 900”."


def test_says_nothing_about_a_tool_that_was_never_called(play):
    answer, _ = play("gia_ban", calls=[None, None])
    assert (answer.text, answer.refused) == (REFUSAL, True)


def test_doubled_distance_is_sent_back(play):
    calls = [trip("Air Blade 2019", 300), trip("Air Blade 2019", 150, round_trip=True)]
    question = "Đi Air Blade 2019 về quê, mỗi chiều 150 km, cả đi lẫn về hết bao nhiêu?"
    answer, _ = play("chi_phi", ["Hết 106.863 đ."], calls, question)
    assert "300 km không có trong câu hỏi" in answer.steps[0].result["lỗi"]
    assert (answer.text, answer.refused) == ("Hết 106.863 đ.", False)


def test_code_reads_the_province_when_the_llm_misses_it(play):
    question = "Air Blade 2019 ở Nghệ An đi 300 km hết bao nhiêu?"
    answer, _ = play("chi_phi", ["Hết 108.953 đ."], [trip("Air Blade 2019")], question)
    assert answer.steps[0].arguments["province"] == "Nghệ An"
    assert not answer.refused


def test_drops_arguments_the_question_never_mentions():
    made_up = {"vehicle": "Fortuner", "km": 150, "people": 4, "load_kg": 500, "air_con": True}
    assert keep_mentioned(made_up, "Fortuner đi 150 km") == {"vehicle": "Fortuner", "km": 150}
    assert keep_mentioned(made_up, "Fortuner chở 4 người và 5 tạ gạo, bật máy lạnh") == made_up
    place = {"province": "Nghệ An"}
    assert keep_mentioned(place, "Giá xăng E5?") == {}
    assert keep_mentioned(place, "Giá xăng E5 Nghệ An?") == place
    assert keep_mentioned(place, "Giá xăng E5 ở Vinh?") == place


def test_document_answer_carries_the_source_of_its_quote(play):
    answer, _ = play("tai_lieu", [GOOD])
    assert (answer.text, answer.sources) == ("6 tháng một lần", [{"title": "TT 30", "page": 55}])


@pytest.mark.parametrize(
    "draft",
    [
        NOT_FOUND,
        "6 tháng một lần",
        "Trích: Chu kỳ kiểm định của xe là 12 tháng\nGiải thích: Đúng loại xe.\nTrả lời: 12 tháng",
        "Trích: Chu kỳ định kỳ (2): 06\nGiải thích: Đúng loại xe.\nTrả lời: 6 tháng, phí 90.000 đ",
        "Trích: Chu kỳ định kỳ (2): 12\nGiải thích: Đúng loại xe.\nTrả lời: Mỗi năm một lần",
    ],
    ids=["không có", "thiếu câu trích", "bịa câu trích", "bịa con số", "sửa số trong câu trích"],
)
def test_unsupported_document_answer_is_refused(play, draft):
    answer, _ = play("tai_lieu", [draft, draft])
    assert (answer.text, answer.refused) == (REFUSAL, True)


@pytest.mark.parametrize(("score", "refused"), [(0.4, True), (0.7, False)])
def test_out_of_scope_is_refused_unless_a_passage_is_close(play, score, refused):
    answer, asked = play("ngoai_pham_vi", [GOOD], score=score)
    assert answer.refused == refused
    assert len(asked) == (0 if refused else 1)


def test_reads_vietnamese_numbers():
    assert numbers("17.900 đ, 5,97 lít, DO 0,05S-II, mục 3.1.2") == {17900, 5.97, 0.05, 3, 1, 2}
    assert unknown_numbers("Hết 6 lít", ["06 lít"]) == ""
    assert unknown_numbers("Hết 6,5 lít", ["06 lít"]) == "Số 6,5 không có trong dữ liệu."


def test_finds_the_passage_of_a_quote():
    assert find_quote("Chu kỳ  định kỳ (2):\n06", PASSAGES)[0] == 1
    # Chép sai một chữ vẫn nhận ra, còn sai số hoặc câu khác thì không.
    assert find_quote("Xe đã được miễn kiểm định lần đầu", PASSAGES)[0] == 0
    for made_up in ("Chu kỳ định kỳ (2): 12", "Xe phải kiểm định mỗi 12 tháng", "..."):
        assert find_quote(made_up, PASSAGES) == (None, None)


def test_a_quote_cannot_mix_two_rows_of_a_table():
    table = """## Phụ lục V
| Xe đến 08 chỗ; Thời gian sản xuất trên 07 năm đến 20 năm; Chu kỳ định kỳ: 12
| Xe đến 08 chỗ; Thời gian sản xuất trên 20 năm; Chu kỳ định kỳ: 06"""
    mixed = "Xe đến 08 chỗ; Thời gian sản xuất trên 07 năm; Chu kỳ định kỳ: 06"
    assert find_quote(mixed, [table]) == (None, None)
    source, part = find_quote(mixed.replace("06", "12"), [table])
    assert (source, unknown_numbers("12 tháng", [part])) == (0, "")
    assert unknown_numbers("6 tháng", [part])


@pytest.mark.parametrize(
    ("answer", "wrong"),
    [
        ("Tiêu hao 0,44 lít E5 RON 92-II mỗi 100 km", True),
        ("Tiêu hao 0,44 lít/100 km", True),
        ("Tiêu hao 1,82 lít xăng trên 100 km", False),
        ("Đi 24 km hết 0,44 lít (1,82 lít/100 km)", False),
        ("Hết 0,44 lít với mức 1,82 lít/100 km", False),
        ("Hết 0,44 lít cho 24 km", False),
    ],
)
def test_the_trip_total_is_not_the_consumption(answer, wrong):
    source = '"mức tiêu hao": "1,82 lít/100 km", "số lít cả chuyến": "0,44 lít E5 RON 92-II"'
    assert bool(wrong_rate(answer, source)) == wrong
