import pytest

from safety import bounded_sql, validate_sql


@pytest.mark.parametrize("statement", [
    "SELECT 1 AS ok",
    "SELECT * FROM main.sales.orders WHERE amount > 100",
    "WITH x AS (SELECT 1 AS n) SELECT SUM(n) FROM x",
    "SELECT 1 UNION ALL SELECT 2",
    "SELECT DATE_TRUNC('month', order_date), COUNT(*) FROM main.sales.orders GROUP BY 1",
    "SELECT ROW_NUMBER() OVER (ORDER BY amount) FROM main.sales.orders",
    "SELECT CAST(amount AS DOUBLE), COALESCE(name, 'unknown') FROM main.sales.orders",
    "SELECT 'DROP TABLE orders; SELECT secret' AS harmless_text",
    "SELECT * FROM main.sales.orders -- DELETE FROM orders",
])
def test_accepts_read_queries(statement):
    assert validate_sql(statement)


@pytest.mark.parametrize("statement", [
    "", "SELECT 1; DROP TABLE orders", "DELETE FROM orders",
    "CREATE TABLE x AS SELECT 1", "SHOW TABLES", "DESCRIBE orders",
    "UPDATE orders SET amount = 0", "INSERT INTO orders SELECT 1",
    "MERGE INTO orders USING updates ON orders.id = updates.id WHEN MATCHED THEN DELETE",
    "SELECT secret('scope', 'key')", "SELECT ai_query('endpoint', 'hello')",
    "SELECT custom_udf(amount) FROM orders",
    "SELECT main.sales.custom_udf(amount) FROM orders",
    "SELECT * FROM read_files('s3://bucket')",
    "SELECT * FROM parquet.`s3://bucket/file`",
    "SELECT * INTO other_table FROM orders",
])
def test_rejects_unsafe_or_unsupported_queries(statement):
    with pytest.raises(ValueError):
        validate_sql(statement)


def test_caps_entire_query():
    query = bounded_sql("SELECT 1 UNION ALL SELECT 2", 10)
    assert query.endswith("AS _answer LIMIT 11")


def test_invalid_cap():
    with pytest.raises(ValueError):
        bounded_sql("SELECT 1", 1001)
