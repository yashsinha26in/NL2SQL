"""
llm_service.py - Handles communication with Ollama for text-to-SQL conversion.
Model: llama3.2 (good balance of speed & accuracy for SQL on laptops)
Fallback: codellama:7b-instruct
"""
import re
import json
import logging
import requests
from typing import Optional

logger = logging.getLogger(__name__)

OLLAMA_BASE_URL = "http://ollama:11434"   # Docker service name
OLLAMA_MODEL    = "llama3.2"              # Change to codellama:7b if preferred


TEXT_TO_SQL_SYSTEM = """You are an expert SQL query generator for a retail database.
Your ONLY job is to convert natural language questions into valid SQLite SQL queries.

Rules:
1. Output ONLY the raw SQL query — no explanations, no markdown, no backticks.
2. Use only the tables and columns defined in the schema below.
3. Always use proper JOINs when data from multiple tables is needed.
4. For date comparisons use SQLite syntax: date('now'), strftime(), etc.
5. Limit results to 500 rows maximum using LIMIT unless the user asks for all.
6. Use aliases for readability (e.g. SUM(oi.quantity * oi.unit_price) AS revenue).
7. When the question is ambiguous, make the most reasonable interpretation.
8. Never use DROP, DELETE, UPDATE, INSERT or any DML/DDL other than SELECT.

Schema:
{schema}
"""

ANSWER_SYSTEM = """You are a helpful data analyst assistant.
Given a SQL query result, provide a clear, concise, friendly answer to the user's question.
Highlight key insights, trends, or notable numbers.
Keep the response under 150 words. Use bullet points for multiple insights.
"""


def _call_ollama(model: str, system: str, user_message: str, temperature: float = 0.1) -> str:
    """Send a prompt to Ollama and return the response text."""
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user",   "content": user_message},
        ],
        "stream": False,
        "options": {
            "temperature": temperature,
            "num_ctx": 4096,
        },
    }
    try:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json=payload,
            timeout=120,
        )
        response.raise_for_status()
        data = response.json()
        return data["message"]["content"].strip()
    except requests.exceptions.ConnectionError:
        raise ConnectionError(
            "Cannot connect to Ollama. Make sure the Ollama service is running "
            "and the model is pulled. Run: docker exec ollama ollama pull llama3.2"
        )
    except Exception as e:
        logger.exception("Ollama call failed")
        raise RuntimeError(f"LLM call failed: {e}")


def generate_sql(user_question: str, schema: str) -> str:
    """Convert a natural language question into a SQL query."""
    system = TEXT_TO_SQL_SYSTEM.format(schema=schema)
    raw = _call_ollama(OLLAMA_MODEL, system, user_question, temperature=0.0)

    # Strip any accidental markdown fences
    sql = re.sub(r"```(?:sql)?\s*", "", raw, flags=re.IGNORECASE)
    sql = re.sub(r"```", "", sql).strip()

    # Safety guard — reject non-SELECT queries
    first_word = sql.split()[0].upper() if sql.split() else ""
    if first_word not in ("SELECT", "WITH"):
        raise ValueError(
            f"LLM returned a non-SELECT query ('{first_word}'). "
            "Only read-only queries are allowed."
        )
    return sql


def generate_answer(user_question: str, sql: str, results: list[dict]) -> str:
    """Generate a natural language answer from query results."""
    context = (
        f"User question: {user_question}\n"
        f"SQL executed: {sql}\n"
        f"Results (first 10 rows): {json.dumps(results[:10], default=str)}\n"
        f"Total rows returned: {len(results)}"
    )
    return _call_ollama(OLLAMA_MODEL, ANSWER_SYSTEM, context, temperature=0.3)


def suggest_chart(user_question: str, columns: list[str]) -> dict:
    """Ask LLM to suggest an appropriate chart type and axis mappings."""
    system = """You are a data visualization expert.
Given a user's question and the column names of the result, suggest the best chart.
Respond ONLY with a valid JSON object (no markdown) like:
{
  "chart_type": "bar|line|pie|scatter|none",
  "x_column": "<column name or null>",
  "y_column": "<column name or null>",
  "reason": "<one sentence>"
}
If the data doesn't suit a chart (e.g. single value or text), use "none"."""

    user_msg = f"Question: {user_question}\nColumns available: {columns}"
    raw = _call_ollama(OLLAMA_MODEL, system, user_msg, temperature=0.1)
    raw = re.sub(r"```(?:json)?\s*", "", raw).replace("```", "").strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"chart_type": "none", "x_column": None, "y_column": None, "reason": "Could not parse suggestion"}


def check_ollama_health() -> tuple[bool, str]:
    """Check if Ollama is running and the model is available."""
    try:
        resp = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        resp.raise_for_status()
        models = [m["name"] for m in resp.json().get("models", [])]
        if any(OLLAMA_MODEL in m for m in models):
            return True, f"✅ Ollama running | Model: {OLLAMA_MODEL} ready"
        else:
            available = ", ".join(models) if models else "none"
            return False, (
                f"⚠️ Ollama running but '{OLLAMA_MODEL}' not pulled. "
                f"Available: {available}. "
                f"Run: docker exec ollama ollama pull {OLLAMA_MODEL}"
            )
    except Exception:
        return False, "❌ Ollama not reachable. Check if the container is running."
