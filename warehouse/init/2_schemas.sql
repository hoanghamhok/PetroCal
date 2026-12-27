-- raw_writer: thu thập và ghi dữ liệu gốc.
CREATE SCHEMA raw AUTHORIZATION raw_writer;
CREATE SCHEMA rag AUTHORIZATION raw_writer;

-- dbt_runner: đọc raw, dựng staging và marts.
CREATE SCHEMA staging AUTHORIZATION dbt_runner;
CREATE SCHEMA marts AUTHORIZATION dbt_runner;
GRANT USAGE ON SCHEMA raw TO dbt_runner;
ALTER DEFAULT PRIVILEGES FOR ROLE raw_writer IN SCHEMA raw GRANT SELECT ON TABLES TO dbt_runner;

-- mart_reader: ứng dụng và API, chỉ đọc bảng đã qua kiểm tra và tài liệu đã lập chỉ mục.
GRANT USAGE ON SCHEMA marts, rag TO mart_reader;
ALTER DEFAULT PRIVILEGES FOR ROLE dbt_runner IN SCHEMA marts GRANT SELECT ON TABLES TO mart_reader;
ALTER DEFAULT PRIVILEGES FOR ROLE raw_writer IN SCHEMA rag GRANT SELECT ON TABLES TO mart_reader;
