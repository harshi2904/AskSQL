from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Any

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings

from app.config import get_settings
from app.db import get_schema_snapshot


logger = logging.getLogger("asksql.rag")

TABLE_DESCRIPTIONS = {
    "customers": "Customer master data including names, emails, signup dates, region, and account status.",
    "products": "Product catalog including SKU, category, unit price, and active status.",
    "orders": "Order facts including customer, product, quantity, unit price, order status, and order timestamp.",
}

SAMPLE_QUERIES = {
    "customers": "Find customers by region, signup date, or status.",
    "products": "List best selling products by category and revenue.",
    "orders": "Calculate revenue, order counts, average order value, and trends by date.",
}


class SchemaRetriever:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.persist_dir = Path(self.settings.chroma_dir)
        self.embeddings = None
        self.vector_store = None
        if self.settings.llm_provider == "openai" and self.settings.openai_api_key:
            self.embeddings = OpenAIEmbeddings(
                model=self.settings.embedding_model,
                api_key=self.settings.openai_api_key,
            )
            self.vector_store = Chroma(
                collection_name="asksql_schema",
                embedding_function=self.embeddings,
                persist_directory=str(self.persist_dir),
            )

    def build_documents(self) -> list[Document]:
        docs: list[Document] = []
        for table in get_schema_snapshot():
            table_name = table["table"]
            columns = "\n".join(
                f"- {column['name']} {column['type']} nullable={column['nullable']}"
                for column in table["columns"]
            )
            foreign_keys = json.dumps(table["foreign_keys"], default=str)
            content = (
                f"Table: {table_name}\n"
                f"Description: {TABLE_DESCRIPTIONS.get(table_name, 'Business database table.')}\n"
                f"Columns:\n{columns}\n"
                f"Foreign keys: {foreign_keys}\n"
                f"Sample query intent: {SAMPLE_QUERIES.get(table_name, '')}"
            )
            digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
            docs.append(
                Document(
                    page_content=content,
                    metadata={"table": table_name, "schema_hash": digest},
                )
            )
        return docs

    def refresh(self) -> int:
        docs = self.build_documents()
        if not docs or self.vector_store is None:
            return 0
        ids = [f"table::{doc.metadata['table']}" for doc in docs]
        try:
            self.vector_store.delete(ids=ids)
            self.vector_store.add_documents(docs, ids=ids)
        except Exception:
            logger.exception("Schema embedding refresh failed; lexical schema retrieval will be used.")
            return 0
        return len(docs)

    def retrieve(self, question: str, k: int = 4) -> list[Document]:
        if self.vector_store is None:
            return self._lexical_retrieve(question, k=k)
        try:
            docs = self.vector_store.similarity_search(question, k=k)
            if docs:
                return docs
            self.refresh()
            docs = self.vector_store.similarity_search(question, k=k)
            if docs:
                return docs
        except Exception:
            logger.exception("Vector schema retrieval failed; falling back to lexical schema retrieval.")
        return self._lexical_retrieve(question, k=k)

    def _lexical_retrieve(self, question: str, k: int) -> list[Document]:
        words = {token.lower() for token in question.replace("_", " ").split()}
        scored: list[tuple[int, Document]] = []
        for doc in self.build_documents():
            content = doc.page_content.lower()
            score = sum(1 for word in words if word and word in content)
            table = str(doc.metadata.get("table", "")).lower()
            if table and table in question.lower():
                score += 5
            scored.append((score, doc))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [doc for _, doc in scored[:k]]


def format_schema_context(documents: list[Document]) -> str:
    return "\n\n".join(doc.page_content for doc in documents)
