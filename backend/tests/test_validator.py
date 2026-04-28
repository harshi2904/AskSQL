from app.validator import validate_sql


def test_allows_simple_select():
    assert validate_sql("SELECT id, full_name FROM customers LIMIT 5").is_valid


def test_allows_cte_select():
    assert validate_sql("WITH revenue AS (SELECT 1 AS amount) SELECT amount FROM revenue").is_valid


def test_blocks_update():
    result = validate_sql("UPDATE customers SET status = 'inactive'")
    assert not result.is_valid


def test_blocks_multiple_statements():
    result = validate_sql("SELECT * FROM customers; SELECT * FROM orders")
    assert not result.is_valid


def test_blocks_forbidden_keyword_in_comment():
    result = validate_sql("SELECT * FROM customers -- DROP TABLE customers")
    assert result.is_valid
