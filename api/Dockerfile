FROM python:3.12-slim

WORKDIR /app
COPY pipelines/requirements.txt pipelines/
COPY api/requirements.txt api/
COPY assistant/requirements.txt assistant/
RUN pip install --no-cache-dir -r assistant/requirements.txt

COPY pipelines pipelines
COPY api api
COPY assistant assistant
COPY ml ml

USER nobody
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
