DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'asksql_reader') THEN
        CREATE ROLE asksql_reader LOGIN PASSWORD 'asksql_reader_password';
    END IF;
END
$$;

GRANT CONNECT ON DATABASE asksql TO asksql_reader;
GRANT USAGE ON SCHEMA public TO asksql_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO asksql_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO asksql_reader;
