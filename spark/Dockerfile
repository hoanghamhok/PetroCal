FROM apache/spark:4.1.1-scala2.13-java17-python3-ubuntu

USER root
RUN pip install --no-cache-dir confluent-kafka==2.16.2 "psycopg[binary]==3.3.11" python-dotenv==1.2.5 pytest==9.2.0

# Thư viện để Spark đọc Kafka. Tải sẵn vào image nên lúc chạy không cần mạng.
ARG MAVEN=https://repo1.maven.org/maven2
ADD --chmod=644 \
  $MAVEN/org/apache/spark/spark-sql-kafka-0-10_2.13/4.1.1/spark-sql-kafka-0-10_2.13-4.1.1.jar \
  $MAVEN/org/apache/spark/spark-token-provider-kafka-0-10_2.13/4.1.1/spark-token-provider-kafka-0-10_2.13-4.1.1.jar \
  $MAVEN/org/apache/kafka/kafka-clients/3.9.1/kafka-clients-3.9.1.jar \
  $MAVEN/org/apache/commons/commons-pool2/2.12.1/commons-pool2-2.12.1.jar \
  /opt/spark/jars/

# spark-submit tự thêm thư viện pyspark. Ghi rõ ở đây để pytest cũng tìm thấy.
ENV PYTHONPATH=/opt/petrocal:/opt/spark/python:/opt/spark/python/lib/py4j-0.10.9.9-src.zip
WORKDIR /opt/petrocal
