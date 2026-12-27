"""Tìm các đoạn tài liệu gần nghĩa nhất với câu hỏi."""

import re

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

from assistant.llm import embed

# Người dùng nói "đăng kiểm", "xe gia đình"; thông tư viết "kiểm định", "không kinh doanh vận tải".
FORMAL_TERMS = {
    r"đăng kiểm": "kiểm định",
    r"bao lâu|mấy tháng|mấy năm": "chu kỳ kiểm định",
    r"xe máy(?! chuyên dùng)": "xe mô tô, xe gắn máy",
    r"gia đình|cá nhân|không kinh doanh": "không kinh doanh vận tải",
    r"dịch vụ|taxi|grab|chở khách": "có kinh doanh vận tải",
    r"xe con|\b[4-8] chỗ": "ô tô chở người đến 08 chỗ",
    r"xe khách": "ô tô chở người trên 08 chỗ",
    r"xe tải": "ô tô chở hàng",
    r"mất tiền|tốn tiền|miễn phí|lệ phí": "thu giá, phí",
}


def add_formal_terms(question: str) -> str:
    terms = [
        term
        for pattern, term in FORMAL_TERMS.items()
        if re.search(pattern, question, re.IGNORECASE) and term not in question.lower()
    ]
    return f"{question} ({'; '.join(terms)})" if terms else question


def search(conn: psycopg.Connection, question: str, limit: int = 5) -> list[dict]:
    register_vector(conn)
    # Trung bình của câu gốc và câu thêm từ ngữ, nên một từ thêm sai không kéo lệch hẳn kết quả.
    vector = embed([question, add_formal_terms(question)]).mean(axis=0)
    # Chỉ vài trăm đoạn nên so với tất cả là đủ nhanh và luôn chính xác, chưa cần index HNSW.
    sql = """
        SELECT d.id AS document, d.title, d.url, c.section, c.page, c.text,
               1 - (c.embedding <=> %(vector)s) AS score
        FROM rag.chunk AS c
        JOIN rag.document AS d ON d.id = c.document_id
        ORDER BY c.embedding <=> %(vector)s
        LIMIT %(limit)s"""
    values = {"vector": vector, "limit": limit}
    return conn.cursor(row_factory=dict_row).execute(sql, values).fetchall()
