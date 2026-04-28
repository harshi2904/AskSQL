import re
from dataclasses import dataclass

import sqlparse


FORBIDDEN_PATTERN = re.compile(
    r"\b(DELETE|DROP|INSERT|UPDATE|ALTER|TRUNCATE|CREATE|GRANT|REVOKE|MERGE|CALL|COPY|EXECUTE|VACUUM)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ValidationResult:
    is_valid: bool
    reason: str | None = None


def strip_sql_comments(sql: str) -> str:
    return sqlparse.format(sql, strip_comments=True).strip()


def validate_sql(sql: str) -> ValidationResult:
    if not sql or not sql.strip():
        return ValidationResult(False, "SQL query is empty.")

    cleaned = strip_sql_comments(sql).rstrip(";").strip()
    statements = [statement for statement in sqlparse.parse(cleaned) if statement.tokens]
    if len(statements) != 1:
        return ValidationResult(False, "Only one SQL statement is allowed.")

    first_token = statements[0].token_first(skip_cm=True)
    first_keyword = first_token.value.upper() if first_token else ""
    if first_keyword not in {"SELECT", "WITH"}:
        return ValidationResult(False, "Only SELECT queries are allowed.")

    if FORBIDDEN_PATTERN.search(cleaned):
        return ValidationResult(False, "Query contains a forbidden SQL operation.")

    if ";" in cleaned:
        return ValidationResult(False, "Semicolons inside the SQL statement are not allowed.")

    return ValidationResult(True)
