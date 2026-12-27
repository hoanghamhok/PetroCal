"""Trợ lý viết bằng LangGraph: mỗi bước là một node, nên không bước nào bị bỏ qua.

    classify ─┬─► use_tool ──────┬─► write ─► check ─► trả lời
              └─► find_passages ─┤     ▲────────┤ sai thì viết lại một lần
                                 └─► refuse ◄───┘ vẫn sai, hoặc không có đáp án

agent.py để LLM tự quyết mọi thứ. Ở đây code quyết đường đi và kiểm tra câu trả lời trước khi gửi.
"""

import json
import operator
import re
import time
from dataclasses import dataclass
from functools import cache
from typing import Annotated, Literal, TypedDict

import psycopg
from langchain_core.messages import AIMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import BaseModel

from api.data import provinces_in
from assistant import llm
from assistant.agent import REFUSAL, Answer, Step, show
from assistant.checks import (
    find_quote,
    invented_distance,
    keep_mentioned,
    numbers,
    unknown_numbers,
    wrong_rate,
)
from assistant.tools import Result, describe, run

MAX_TRIES = 2
# LLM đôi khi nhận nhầm câu hỏi về tài liệu là ngoài phạm vi. Đoạn tìm được gần nghĩa hơn mức này
# thì vẫn đọc. Trên dev.json, câu bị nhận nhầm đạt 0,74 còn câu ngoài phạm vi cao nhất là 0,59.
CLOSE_ENOUGH = 0.66

# Mỗi loại câu hỏi về số liệu có đúng một công cụ, nên LLM không thể chọn sai công cụ.
TOOL_OF = {"chi_phi": "trip_cost", "gia_ban": "fuel_price", "thong_so": "find_vehicle"}

CLASSIFY = """Phân loại câu hỏi gửi tới trợ lý về xe và xăng dầu ở Việt Nam:
- chi_phi: chạy một quãng đường hết bao nhiêu tiền xăng dầu.
- gia_ban: giá một lít xăng hoặc dầu đang bán ở một tỉnh.
- thong_so: mức tiêu hao (lít trên 100 km) hoặc dung tích động cơ của một mẫu xe.
- tai_lieu: quy định và thủ tục đăng kiểm, kiểm định, tem, giấy tờ, cải tạo xe; hoặc thông báo điều
  hành giá: giá xăng dầu vào một ngày đã qua, kể cả ở nước ngoài, giá tối đa, thuế, quỹ bình ổn.
- ngoai_pham_vi: mọi thứ khác, ví dụ dự đoán giá, giá vàng, bảo hiểm, bằng lái, sạc xe điện."""

FILL_IN = "Gọi công cụ để trả lời câu hỏi. Chỉ điền tham số mà câu hỏi có nói tới."

NOT_FOUND = "KHÔNG CÓ THÔNG TIN"
FROM_NUMBERS = f"""Trả lời câu hỏi bằng một hoặc hai câu tiếng Việt, chỉ dùng dữ liệu bên dưới.
Chép nguyên con số và đơn vị, không tự tính thêm. Nói rõ tên xe, loại xăng dầu và nơi bán nếu có.
Nếu dữ liệu không có điều được hỏi thì chỉ viết: {NOT_FOUND}"""
FROM_PASSAGES = f"""Trả lời câu hỏi, chỉ dựa vào các đoạn văn bản bên dưới. Viết đúng ba dòng:
Trích: chép nguyên văn câu hoặc dòng chứa câu trả lời
Giải thích: phần trích áp dụng cho câu hỏi thế nào, có phải ngoại lệ không, có đúng loại xe hay \
loại xăng dầu không
Trả lời: một câu ngắn gọn nhưng đầy đủ, dựa đúng vào phần trích

Lưu ý khi đọc:
- Đọc kỹ điều kiện của từng dòng (loại xe, có kinh doanh vận tải hay không, số năm sản xuất) và chọn
  đúng dòng khớp với câu hỏi.
- Xe gia đình là xe không kinh doanh vận tải. Xe 4 đến 9 chỗ thuộc nhóm "đến 08 chỗ", xe khách thuộc
  nhóm "trên 08 chỗ". Chu kỳ đầu dùng cho lần đầu của xe mới, chu kỳ định kỳ dùng cho các lần sau.
- Những điều liệt kê sau chữ "trừ các trường hợp sau" là ngoại lệ, không phải làm theo quy định đó.
- Nếu không đoạn nào nói về điều được hỏi thì chỉ viết: {NOT_FOUND}"""


class Route(BaseModel):
    """Chọn cách trả lời câu hỏi."""

    kind: Literal["chi_phi", "gia_ban", "thong_so", "tai_lieu", "ngoai_pham_vi"]


class State(TypedDict, total=False):
    question: str
    kind: str
    result: Result
    draft: str
    answer: str
    source: int  # đoạn tài liệu chứa câu trích
    problem: str
    tries: int
    refused: bool
    steps: Annotated[list[Step], operator.add]
    tokens_in: Annotated[int, operator.add]
    tokens_out: Annotated[int, operator.add]


@dataclass
class Context:
    conn: psycopg.Connection


@cache
def model() -> ChatOpenAI:
    options = {"temperature": 0, "max_tokens": llm.MAX_TOKENS, "timeout": 180}
    return ChatOpenAI(
        model=llm.LLM_MODEL, base_url=llm.base_url(), api_key=llm.api_key(), **options
    )


def usage(message: AIMessage) -> State:
    used = message.usage_metadata or {}
    return {"tokens_in": used.get("input_tokens", 0), "tokens_out": used.get("output_tokens", 0)}


def fill(schema: type[BaseModel], system: str, question: str) -> tuple[BaseModel | None, State]:
    """Hỏi LLM và nhận về đúng một cấu trúc, None nếu nó trả lời sai định dạng."""
    # Dùng tool calling: ở chế độ json_schema, Qwen3 4B có lúc sinh khoảng trắng không dừng.
    asking = model().with_structured_output(schema, method="function_calling", include_raw=True)
    out = asking.invoke([("system", system), ("user", question)])
    return out["parsed"], usage(out["raw"])


def call_tool(name: str, question: str) -> tuple[dict | None, State]:
    """Tham số LLM điền cho một công cụ, None nếu nó không gọi."""
    # Ollama bỏ qua tool_choice, nên use_tool vẫn phải kiểm tra LLM có gọi hay không.
    asking = model().bind_tools(describe([name]), tool_choice="required")
    reply = asking.invoke([("system", FILL_IN), ("user", question)])
    return (reply.tool_calls[0]["args"] if reply.tool_calls else None), usage(reply)


def say(system: str, question: str) -> tuple[str, State]:
    reply = model().invoke([("system", system), ("user", question)])
    return reply.text.strip(), usage(reply)


def with_problem(state: State) -> str:
    """Câu hỏi, kèm lý do lần trước bị trả lại nếu có."""
    if not state.get("problem"):
        return state["question"]
    return f"{state['question']}\n\nLần trước chưa đạt: {state['problem']} Hãy làm lại."


def classify(state: State) -> State:
    route, used = fill(Route, CLASSIFY, state["question"])
    # Không phân loại được thì cứ tìm trong tài liệu, nếu không có đáp án thì các bước sau sẽ chặn.
    return {"kind": route.kind if route else "tai_lieu", **used}


def use_tool(state: State, runtime: Runtime[Context]) -> State:
    name, question = TOOL_OF[state["kind"]], state["question"]
    arguments, used = call_tool(name, with_problem(state))
    tries = {"tries": state.get("tries", 0) + 1, **used}
    if arguments is None:
        return {"problem": "Chưa gọi công cụ.", **tries}
    arguments = keep_mentioned(arguments, question)
    places = provinces_in(runtime.context.conn, question)
    if name != "find_vehicle" and len(places) == 1:
        # LLM có lúc bỏ sót tỉnh. Danh sách tỉnh có hạn nên code tự đọc được chắc chắn.
        arguments["province"] = places[0]
    invented = invented_distance(arguments, question)
    if invented:
        result = Result({"lỗi": invented}, failed=True)
    else:
        result = run(runtime.context.conn, name, arguments)
    step = Step(name, arguments, result.content, result.failed)
    if result.failed:
        return {"steps": [step], "problem": f"{result.content['lỗi']}.", **tries}
    return {"steps": [step], "result": result, "problem": "", **tries, "tries": 0}


def find_passages(state: State, runtime: Runtime[Context]) -> State:
    arguments = {"question": state["question"]}
    result = run(runtime.context.conn, "search_documents", arguments)
    if state["kind"] == "ngoai_pham_vi" and result.score < CLOSE_ENOUGH:
        return {"refused": True}
    step = Step("search_documents", arguments, result.content)
    return {"result": result, "steps": [step], "kind": "tai_lieu"}


def write(state: State) -> State:
    prompt = FROM_PASSAGES if state["kind"] == "tai_lieu" else FROM_NUMBERS
    # Để LLM viết chữ thường. Bắt điền form bằng tool calling thì nó từ chối cả câu có đáp án.
    draft, used = say(f"{prompt}\n\n{data_of(state)}", with_problem(state))
    return {"draft": draft, "tries": state.get("tries", 0) + 1, **used}


def data_of(state: State) -> str:
    """Dữ liệu LLM được đọc, cũng là thứ duy nhất câu trả lời được dựa vào."""
    if state["kind"] == "tai_lieu":
        return "\n\n".join(passages_of(state))
    return json.dumps(state["result"].content, ensure_ascii=False, indent=1)


def passages_of(state: State) -> list[str]:
    return [f"## {p['nguồn']}\n{p['nội dung']}" for p in state["result"].content]


def check(state: State) -> State:
    """Mọi con số phải có trong dữ liệu. Với tài liệu, câu trích cũng phải có thật."""
    draft, question = state["draft"], state["question"]
    if not draft or NOT_FOUND in draft.upper():
        return {"refused": True}
    if state["kind"] != "tai_lieu":
        problem = unknown_numbers(draft, [data_of(state), question])
        problem = problem or wrong_rate(draft, data_of(state))
        if state["kind"] == "chi_phi":
            total = state["result"].content["tổng tiền"]
            if not numbers(total) <= numbers(draft):
                problem = f"Phải nói tổng tiền là {total}."
        return {"answer": draft, "problem": problem}
    parts = re.search(r"Trích:\s*(.+?)\s*Giải thích:.*Trả lời:\s*(.+)", draft, re.DOTALL)
    if not parts:
        return {"problem": "Phải viết đúng ba dòng Trích, Giải thích và Trả lời."}
    quote, answer = parts.groups()
    source, part = find_quote(quote, passages_of(state))
    if source is None:
        return {"problem": "Phần trích không giống dòng nào trong các đoạn văn bản."}
    return {
        "answer": answer,
        "source": source,
        "problem": unknown_numbers(answer, [part, question]),
    }


def refuse(state: State) -> State:
    return {"refused": True}


def after_classify(state: State) -> str:
    return "use_tool" if state["kind"] in TOOL_OF else "find_passages"


def after_tool(state: State) -> str:
    if not state["problem"]:
        return "write"
    return "use_tool" if state["tries"] < MAX_TRIES else "refuse"


def after_passages(state: State) -> str:
    return "refuse" if state.get("refused") else "write"


def after_check(state: State) -> str:
    if state.get("refused"):
        return "refuse"
    if not state["problem"]:
        return END
    return "write" if state["tries"] < MAX_TRIES else "refuse"


def build():
    builder = StateGraph(State, context_schema=Context)
    for node in (classify, use_tool, find_passages, write, check, refuse):
        builder.add_node(node)
    builder.add_edge(START, "classify")
    builder.add_conditional_edges("classify", after_classify, ["use_tool", "find_passages"])
    builder.add_conditional_edges("use_tool", after_tool, ["write", "use_tool", "refuse"])
    builder.add_conditional_edges("find_passages", after_passages, ["write", "refuse"])
    builder.add_edge("write", "check")
    builder.add_conditional_edges("check", after_check, ["write", "refuse", END])
    builder.add_edge("refuse", END)
    return builder.compile()


graph = build()


def ask(conn: psycopg.Connection, question: str) -> Answer:
    started = time.perf_counter()
    state = graph.invoke({"question": question}, context=Context(conn))
    answer = Answer(
        REFUSAL,
        refused=bool(state.get("refused")),
        steps=state.get("steps", []),
        tokens_in=state["tokens_in"],
        tokens_out=state["tokens_out"],
        seconds=time.perf_counter() - started,
    )
    if answer.refused:
        # Lỗi của công cụ là lý do hữu ích: "Không tìm thấy xe…", "chưa có mức tiêu hao…".
        if answer.steps and answer.steps[-1].failed:
            answer.text += f" {answer.steps[-1].result['lỗi']}."
        return answer
    answer.text, answer.sources = state["answer"].strip(), state["result"].sources
    if state["kind"] == "tai_lieu":
        answer.sources = [answer.sources[state["source"]]]
    return answer


if __name__ == "__main__":
    show(ask)
