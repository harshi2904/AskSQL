import React, { useMemo, useState } from "react";
import { Bot, Clock, Database, Loader2, Send, Table2, TerminalSquare } from "lucide-react";
import { createRoot } from "react-dom/client";
import "./styles.css";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

function getSchemaIssue(message) {
  const columnMatch = message.match(/column '([^']+)' does not exist/i);
  const columnsMatch = message.match(/available columns in ([\w]+) table are: ([^.]+)\./i);
  if (!columnMatch || !columnsMatch) return null;

  const missingColumn = columnMatch[1];
  const availableColumns = columnsMatch[2].split(",").map((column) => column.trim());
  const suggestionMap = {
    phone: "email",
    phone_number: "email",
    mobile: "email",
    contact_number: "email",
  };

  return {
    missingColumn,
    table: columnsMatch[1],
    suggestion: suggestionMap[missingColumn] || null,
    availableColumns,
  };
}

function applySuggestion(question, issue) {
  if (!issue?.suggestion) return question;
  const replacements = {
    phone_number: /\b(phone numbers|phone number|phone|mobile number|mobile|contact number)\b/gi,
  };
  const pattern = replacements[issue.missingColumn] || new RegExp(`\\b${issue.missingColumn}\\b`, "gi");
  return question.replace(pattern, issue.suggestion);
}

function ResultTable({ rows }) {
  const columns = useMemo(() => {
    const set = new Set();
    rows.forEach((row) => Object.keys(row).forEach((key) => set.add(key)));
    return Array.from(set);
  }, [rows]);

  if (!rows.length) {
    return <div className="empty">No rows returned.</div>;
  }

  return (
    <div className="tableWrap">
      <table>
        <thead>
          <tr>{columns.map((column) => <th key={column}>{column}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index}>
              {columns.map((column) => <td key={column}>{String(row[column] ?? "")}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function SchemaMismatch({ explanation, question, onSuggestion }) {
  const issue = getSchemaIssue(explanation);

  return (
    <div className="schemaWarning">
      <h3>Warning: Query could not be executed due to schema mismatch.</h3>
      {issue && <p>Column '{issue.missingColumn}' not found.</p>}
      <p>{explanation}</p>
      {issue?.suggestion && (
        <p className="suggestion">
          Did you mean:{" "}
          <button type="button" onClick={() => onSuggestion(applySuggestion(question, issue))}>
            {issue.suggestion}
          </button>
          ?
        </p>
      )}
    </div>
  );
}

function App() {
  const [question, setQuestion] = useState("Top 5 customers by revenue last month");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function submitQuestion(rawQuestion) {
    const trimmed = rawQuestion.trim();
    if (!trimmed || loading) return;

    setError("");
    setLoading(true);
    setMessages((current) => [...current, { role: "user", question: trimmed }]);

    try {
      const response = await fetch(`${API_URL}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: trimmed }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || "AskSQL request failed.");
      setMessages((current) => [...current, { role: "assistant", ...payload }]);
      setQuestion("");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function askQuestion(event) {
    event.preventDefault();
    await submitQuestion(question);
  }

  return (
    <main className="shell">
      <aside className="sidebar">
        <div className="brand">
          <Database size={28} />
          <div>
            <h1>AskSQL</h1>
            <p>Agentic text-to-SQL for PostgreSQL</p>
          </div>
        </div>
        <div className="metric">
          <TerminalSquare size={18} />
          <span>SELECT-only validation</span>
        </div>
        <div className="metric">
          <Table2 size={18} />
          <span>Schema RAG with Chroma</span>
        </div>
        <div className="metric">
          <Clock size={18} />
          <span>Retries, logging, latency</span>
        </div>
      </aside>

      <section className="workspace">
        <div className="thread">
          {messages.length === 0 && (
            <div className="welcome">
              <Bot size={36} />
              <h2>Ask a revenue, customer, order, or product question.</h2>
            </div>
          )}

          {messages.map((message, index) => {
            const isSchemaMismatch =
              message.role === "assistant" &&
              message.result.length === 0 &&
              getSchemaIssue(message.explanation);

            return (
              <article className={`message ${message.role}`} key={index}>
                {message.role === "user" ? (
                  <p>{message.question}</p>
                ) : (
                  <>
                    <div className="meta">
                      <span>{message.latency_ms} ms</span>
                      <span>{message.retries} retries</span>
                      <span>{message.tables.join(", ")}</span>
                    </div>
                    {message.query && <pre className="sql"><code>{message.query}</code></pre>}
                    {isSchemaMismatch ? (
                      <SchemaMismatch
                        explanation={message.explanation}
                        question={messages[index - 1]?.question || ""}
                        onSuggestion={submitQuestion}
                      />
                    ) : (
                      <>
                        <ResultTable rows={message.result} />
                        <p className="explanation">{message.explanation}</p>
                      </>
                    )}
                  </>
                )}
              </article>
            );
          })}
        </div>

        {error && <div className="error">{error}</div>}

        <form className="composer" onSubmit={askQuestion}>
          <input
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Ask: Top 5 customers by revenue last month"
          />
          <button type="submit" disabled={loading} aria-label="Send question">
            {loading ? <Loader2 className="spin" size={20} /> : <Send size={20} />}
          </button>
        </form>
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
