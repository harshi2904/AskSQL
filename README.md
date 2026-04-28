# AskSQL

AskSQL is a production-style Text-to-SQL Agentic RAG project. Users ask plain-English questions, the backend retrieves relevant PostgreSQL schema context, generates a safe SQL query with an LLM, validates it, executes it through a read-only connection, retries on errors, and returns the SQL, rows, and a natural-language explanation.

## Architecture

1. User asks a question in the React chat UI.
2. FastAPI receives `POST /ask`.
3. `SchemaRetriever` introspects PostgreSQL tables and stores schema documents in Chroma.
4. The top relevant schema documents are retrieved for the question.
5. GPT-4o generates PostgreSQL SQL using only that schema context.
6. `validator.py` blocks non-SELECT SQL and forbidden operations by regex and statement parsing.
7. PostgreSQL `EXPLAIN` validates syntax before execution.
8. The query runs through a read-only database URL with statement timeout.
9. Failed validation or execution is fed back to the LLM for retry.
10. The final response includes `query`, `result`, `explanation`, `latency_ms`, `retries`, and relevant tables.

## Repository

```text
backend/
  app/
    main.py        FastAPI app and routes
    db.py          SQLAlchemy engines, schema inspection, read-only execution
    agent.py       Text-to-SQL orchestration, retry, explanation
    rag.py         Schema embeddings and Chroma retrieval
    validator.py   SELECT-only safety layer
    schemas.py     API request/response models
  seed.sql         Customers, products, orders sample dataset
frontend/
  src/
    App.jsx        Chat UI
    styles.css     Responsive interface styling
infra/
  create-readonly-user.sql
docker-compose.yml
.env.example
```

## Setup

### 1. Start PostgreSQL

```bash
docker compose up -d
```

The seed creates `customers`, `products`, and `orders`, then creates a read-only `asksql_reader` role.

### 2. Configure environment

```bash
cp .env.example .env
```

For free local use, keep these values in `.env`:

```env
LLM_PROVIDER=offline
OPENAI_API_KEY=
```

Offline mode uses built-in SQL templates for the sample database and does not call OpenAI. To use real LLM generation later, set:

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-your-key
```

### 3. Run backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Backend runs on `http://localhost:8000`.

### 4. Run frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend runs on `http://localhost:5173`.

For deployed environments, set `VITE_API_URL` to the backend URL.

## API

### `POST /ask`

Request:

```json
{
  "question": "Top 5 customers by revenue last month"
}
```

Response:

```json
{
  "query": "SELECT ...",
  "result": [{ "full_name": "Maya Patel", "revenue": "1847.00" }],
  "explanation": "The query ranks paid orders from last month by revenue.",
  "latency_ms": 2431,
  "retries": 0,
  "tables": ["orders", "customers", "products"]
}
```

## Safety

AskSQL uses layered safety:

- Regex blocks `DELETE`, `DROP`, `INSERT`, `UPDATE`, `ALTER`, `TRUNCATE`, `CREATE`, `COPY`, and related operations.
- Only one SQL statement is allowed.
- The first statement token must be `SELECT` or `WITH`.
- PostgreSQL syntax is checked with `EXPLAIN`.
- Runtime execution uses `READONLY_DATABASE_URL`.
- The database role created by Docker has `SELECT` privileges only.
- Statement timeout and max returned rows reduce runaway query risk.

## Free Offline Mode

If you do not want to pay for OpenAI API usage, keep `LLM_PROVIDER=offline` in `.env`. The backend will avoid OpenAI embeddings and chat completions, use lexical schema retrieval, and generate safe SQL from built-in templates for the included sample dataset.

## Interview Notes

The core design mirrors modern SQL agent workflows: table selection, schema retrieval, SQL generation, validation, execution, retry, and final answer synthesis. The RAG layer keeps prompts grounded in live database metadata, while validation and read-only execution provide deterministic controls outside the LLM. The retry loop is intentionally small and observable through logs and `retries`, which is closer to production behavior than an unconstrained agent loop.

## Deployment

- Backend: deploy FastAPI to Render, AWS EC2, ECS, or another Python runtime.
- Database: use managed PostgreSQL such as AWS RDS, Neon, Supabase, or Render PostgreSQL.
- Frontend: deploy Vite React to Vercel and set `VITE_API_URL` to the backend URL.
- Chroma: for a single backend instance, local persistent Chroma is fine. For multi-instance deployment, move schema vectors to a managed vector store or shared volume.
