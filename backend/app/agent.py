from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from app.config import get_settings
from app.db import execute_select, explain_select, get_schema_snapshot
from app.ollama_client import get_ollama_llm
from app.rag import SchemaRetriever, format_schema_context
from app.validator import validate_sql


logger = logging.getLogger("asksql.agent")


SQL_SYSTEM_PROMPT = """You are a PostgreSQL expert.
Generate ONLY SQL queries.
Use ONLY the given schema.
Do NOT hallucinate columns.
ONLY generate SELECT queries.
No explanations, only SQL.

Schema:
{schema}

Question:
{question}"""


SQL_REPAIR_PROMPT = """You are a PostgreSQL expert.
Use ONLY the given schema.
ONLY generate SELECT queries.
No explanations, only SQL.

Schema:
{schema}

Question:
{question}

The following SQL failed:
{sql}

Error:
{error}

Fix the SQL. Return ONLY corrected SQL."""


EXPLANATION_PROMPT = """Explain this SQL query in simple business terms:
{sql}

Use 2 short sentences. Do not include a step-by-step breakdown."""


@dataclass
class AgentResponse:
    query: str
    result: list[dict[str, Any]]
    explanation: str
    latency_ms: int
    retries: int
    tables: list[str]


@dataclass(frozen=True)
class SchemaIssue:
    table: str
    column: str
    message: str


class AskSQLAgent:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.llm = get_ollama_llm()
        self.retriever = SchemaRetriever()

    def answer(self, question: str) -> AgentResponse:
        started = time.perf_counter()
        documents = self.retriever.retrieve(question)
        schema_context = format_schema_context(documents)
        tables = [doc.metadata.get("table", "unknown") for doc in documents]
        schema_issue = self._detect_missing_requested_column(question)
        if schema_issue:
            latency_ms = int((time.perf_counter() - started) * 1000)
            logger.info(
                "AskSQL schema-aware response",
                extra={"question": question, "table": schema_issue.table, "column": schema_issue.column},
            )
            return AgentResponse("", [], schema_issue.message, latency_ms, 0, [schema_issue.table])

        last_error: str | None = None
        sql = ""

        for attempt in range(self.settings.max_retries + 1):
            if attempt == 0:
                sql = self.generate_sql(question, schema_context)
            else:
                sql = self._repair_sql(question, schema_context, sql, last_error or "Unknown SQL error.")

            validation = validate_sql(sql)
            if not validation.is_valid:
                last_error = validation.reason
                logger.warning("SQL validation failed", extra={"question": question, "sql": sql, "reason": last_error})
                continue

            try:
                explain_select(sql)
                rows = execute_select(sql)
                explanation = self._explain(question, sql, rows)
                latency_ms = int((time.perf_counter() - started) * 1000)
                logger.info(
                    "AskSQL query succeeded",
                    extra={"question": question, "sql": sql, "latency_ms": latency_ms, "retries": attempt},
                )
                return AgentResponse(sql, rows, explanation, latency_ms, attempt, tables)
            except Exception as exc:
                last_error = str(exc)
                schema_issue = self._schema_issue_from_sql_error(last_error, sql, question)
                if schema_issue:
                    latency_ms = int((time.perf_counter() - started) * 1000)
                    logger.info(
                        "AskSQL graceful schema error",
                        extra={
                            "question": question,
                            "sql": sql,
                            "table": schema_issue.table,
                            "column": schema_issue.column,
                            "retries": attempt,
                        },
                    )
                    return AgentResponse(sql, [], schema_issue.message, latency_ms, attempt, [schema_issue.table])
                logger.warning("SQL execution failed", extra={"question": question, "sql": sql, "error": last_error})

        raise RuntimeError(f"Unable to produce a valid SQL query after retries. Last error: {last_error}")

    def generate_sql(self, question: str, schema_context: str) -> str:
        messages = [
            SystemMessage(content=SQL_SYSTEM_PROMPT.format(schema=schema_context, question=question)),
        ]
        response = self.llm.invoke(messages)
        return self._clean_sql(str(response.content))

    def _repair_sql(self, question: str, schema_context: str, sql: str, error: str) -> str:
        messages = [
            HumanMessage(
                content=SQL_REPAIR_PROMPT.format(
                    schema=schema_context,
                    question=question,
                    sql=sql,
                    error=error,
                )
            ),
        ]
        response = self.llm.invoke(messages)
        return self._clean_sql(str(response.content))

    def _explain(self, question: str, sql: str, rows: list[dict[str, Any]]) -> str:
        messages = [
            HumanMessage(content=EXPLANATION_PROMPT.format(sql=sql)),
        ]
        response = self.llm.invoke(messages)
        explanation = str(response.content).strip()
        if rows:
            return f"{explanation} The query returned {len(rows)} row(s)."
        return f"{explanation} The query ran successfully but returned no rows."

    @staticmethod
    def _clean_sql(content: str) -> str:
        cleaned = content.strip()
        fenced = re.search(r"```(?:sql)?\s*(.*?)\s*```", cleaned, re.DOTALL | re.IGNORECASE)
        if fenced:
            cleaned = fenced.group(1).strip()
        cleaned = re.sub(r"^\s*SQL\s*:\s*", "", cleaned, flags=re.IGNORECASE)
        return cleaned.strip().rstrip(";")

    def _detect_missing_requested_column(self, question: str) -> SchemaIssue | None:
        question_normalized = question.lower().replace("-", " ").replace("_", " ")
        requested_column = self._requested_column_alias(question_normalized)
        if not requested_column:
            return None

        table_name = self._infer_table_name(question_normalized)
        if not table_name:
            return None

        columns = self._columns_for_table(table_name)
        if requested_column in columns:
            return None

        return SchemaIssue(
            table=table_name,
            column=requested_column,
            message=self._missing_column_message(table_name, requested_column, columns),
        )

    def _schema_issue_from_sql_error(self, error: str, sql: str, question: str) -> SchemaIssue | None:
        match = re.search(r'column\s+"?([a-zA-Z_][a-zA-Z0-9_]*)"?\s+does not exist', error, re.IGNORECASE)
        if not match:
            return None

        column = match.group(1)
        table_name = self._infer_table_name(sql.lower()) or self._infer_table_name(question.lower())
        if not table_name:
            return None

        columns = self._columns_for_table(table_name)
        return SchemaIssue(
            table=table_name,
            column=column,
            message=self._missing_column_message(table_name, column, columns),
        )

    @staticmethod
    def _requested_column_alias(question_normalized: str) -> str | None:
        aliases = {
            "phone_number": [
                "phone number",
                "phone numbers",
                "phone_number",
                "phone",
                "mobile number",
                "mobile",
                "contact number",
            ],
            "address": ["address", "addresses"],
            "age": ["age", "ages"],
        }
        for canonical, phrases in aliases.items():
            if any(phrase in question_normalized for phrase in phrases):
                return canonical
        return None

    @staticmethod
    def _infer_table_name(text: str) -> str | None:
        table_terms = {
            "customers": ["customers", "customer"],
            "orders": ["orders", "order"],
            "products": ["products", "product"],
        }
        for table, terms in table_terms.items():
            if any(re.search(rf"\b{re.escape(term)}\b", text) for term in terms):
                return table
        return None

    @staticmethod
    def _columns_for_table(table_name: str) -> list[str]:
        for table in get_schema_snapshot():
            if table["table"] == table_name:
                return [column["name"] for column in table["columns"]]
        return []

    @staticmethod
    def _missing_column_message(table_name: str, column: str, columns: list[str]) -> str:
        available = ", ".join(columns) if columns else "none"
        return (
            f"The column '{column}' does not exist in the database. "
            f"Available columns in {table_name} table are: {available}."
        )
