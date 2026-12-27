"""Cảnh báo khi một task Airflow lỗi hẳn, tức là sau khi đã hết số lần thử lại."""

import logging
import os

import requests

log = logging.getLogger(__name__)


def notify_failure(context: dict) -> None:
    ti = context["task_instance"]
    message = f"PetroCal: {ti.dag_id}.{ti.task_id} lỗi ở lần thử {ti.try_number} ({ti.run_id})"
    log.error(message)
    url = os.environ.get("ALERT_WEBHOOK_URL")
    if not url:
        return
    try:
        # Slack đọc "text", Discord đọc "content".
        requests.post(url, json={"text": message, "content": message}, timeout=10)
    except requests.RequestException as error:
        # Không ghi nội dung lỗi vì có thể chứa địa chỉ webhook.
        log.warning("Không gửi được cảnh báo: %s", type(error).__name__)
