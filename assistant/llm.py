"""Gọi mô hình qua API kiểu OpenAI. Mặc định là Ollama trên máy nên miễn phí.

Đổi nhà cung cấp chỉ cần đổi LLM_BASE_URL, LLM_API_KEY, LLM_MODEL và EMBED_MODEL trong .env.
"""

import json
import os
from dataclasses import dataclass, field

import httpx
import numpy as np

import pipelines.config  # noqa: F401  đọc .env

LLM_MODEL = os.environ.get("LLM_MODEL") or "qwen3:4b-instruct-2507-q4_K_M"
EMBED_MODEL = os.environ.get("EMBED_MODEL") or "bge-m3"
# Mô hình nhỏ đôi khi sinh chữ không dừng, giới hạn để một câu hỏi không chiếm GPU mãi.
MAX_TOKENS = 800


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclass
class Reply:
    text: str
    message: dict  # nguyên văn, để gửi lại ở vòng sau
    calls: list[ToolCall] = field(default_factory=list)
    tokens_in: int = 0
    tokens_out: int = 0


def base_url() -> str:
    return (os.environ.get("LLM_BASE_URL") or "http://127.0.0.1:11434/v1").rstrip("/")


def api_key() -> str:
    return os.environ.get("LLM_API_KEY") or "ollama"


def post(path: str, body: dict) -> dict:
    headers = {"Authorization": f"Bearer {api_key()}"}
    # Lần gọi đầu có thể lâu vì Ollama phải nạp mô hình vào GPU.
    res = httpx.post(f"{base_url()}/{path}", json=body, headers=headers, timeout=180)
    res.raise_for_status()
    return res.json()


def chat(messages: list[dict], tools: list[dict]) -> Reply:
    body = {"model": LLM_MODEL, "temperature": 0, "max_tokens": MAX_TOKENS}
    body |= {"messages": messages, "tools": tools}
    data = post("chat/completions", body)
    message = data["choices"][0]["message"]
    calls = [
        ToolCall(call["id"], call["function"]["name"], parse(call["function"]["arguments"]))
        for call in message.get("tool_calls") or []
    ]
    usage = data.get("usage") or {}
    tokens = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
    return Reply(message.get("content") or "", message, calls, *tokens)


def parse(arguments: str) -> dict:
    """Mô hình nhỏ đôi khi sinh JSON hỏng. Trả về rỗng để công cụ báo thiếu tham số."""
    try:
        value = json.loads(arguments)
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def embed(texts: list[str]) -> np.ndarray:
    """Vector của từng đoạn văn. Câu hỏi và tài liệu phải dùng cùng một mô hình."""
    vectors = []
    for start in range(0, len(texts), 32):
        body = {"model": EMBED_MODEL, "input": texts[start : start + 32]}
        rows = sorted(post("embeddings", body)["data"], key=lambda row: row["index"])
        vectors += [row["embedding"] for row in rows]
    return np.array(vectors, dtype=np.float32)
