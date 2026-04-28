import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.agent import AskSQLAgent
from app.config import get_settings
from app.rag import SchemaRetriever
from app.schemas import AskRequest, AskResponse


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

settings = get_settings()
agent: AskSQLAgent | None = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    global agent
    SchemaRetriever().refresh()
    agent = AskSQLAgent()
    yield


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(payload: AskRequest) -> AskResponse:
    if agent is None:
        raise HTTPException(status_code=503, detail="Agent is still starting.")
    try:
        response = agent.answer(payload.question)
        return AskResponse(
            query=response.query,
            result=response.result,
            explanation=response.explanation,
            latency_ms=response.latency_ms,
            retries=response.retries,
            tables=response.tables,
        )
    except Exception as exc:
        logging.exception("AskSQL request failed")
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/admin/reindex-schema")
def reindex_schema() -> dict[str, int]:
    count = SchemaRetriever().refresh()
    return {"indexed_tables": count}
