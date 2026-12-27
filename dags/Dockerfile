ARG AIRFLOW_VERSION=3.4.1
FROM apache/airflow:${AIRFLOW_VERSION}-python3.12
ARG AIRFLOW_VERSION

# Thư viện của pipeline, theo đúng bộ phiên bản Airflow đã kiểm thử.
RUN pip install --no-cache-dir "apache-airflow==${AIRFLOW_VERSION}" \
      beautifulsoup4 pandas "psycopg[binary]" python-dotenv requests \
      --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-3.12.txt"

# dbt có môi trường riêng vì thư viện của nó xung đột với Airflow.
COPY warehouse/requirements.txt /tmp/dbt.txt
RUN python -m venv /home/airflow/dbt && /home/airflow/dbt/bin/pip install --no-cache-dir -r /tmp/dbt.txt

# Thư viện học máy cũng ở riêng.
COPY pipelines/requirements.txt /tmp/pipelines/
COPY ml/requirements.txt /tmp/ml/
RUN python -m venv /home/airflow/ml && /home/airflow/ml/bin/pip install --no-cache-dir -r /tmp/ml/requirements.txt

ENV PYTHONPATH=/opt/petrocal \
    DBT_PROJECT_DIR=/opt/petrocal/warehouse \
    DBT_PROFILES_DIR=/opt/petrocal/warehouse \
    DBT_TARGET_PATH=/tmp/dbt/target \
    DBT_LOG_PATH=/tmp/dbt/logs
