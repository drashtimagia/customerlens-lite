import json
import os
from typing import Any

import duckdb
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import requests

from pydantic import BaseModel

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.openapi.docs import get_swagger_ui_html, get_redoc_html
from fastapi.responses import HTMLResponse

PARQUET_PATH = "telemetry.parquet"

app = FastAPI(
    title="CustomerLens Lite",
    description=(
        "Customer centric observability demo. "
        "Release aware regression detection across high cardinality dimensions like customer_id, region, and service. "
        "Columnar storage with Parquet, fast analytical queries with DuckDB, optional AI incident summaries."
    ),
    version="0.1.0",
    docs_url=None,
    redoc_url=None,
)

app.mount("/static", StaticFiles(directory="static"), name="static")

class IngestEvent(BaseModel):
    ts: str
    customer_id: str
    tier: str
    region: str
    service: str
    release: str
    latency_ms: float
    status_code: int
    request_id: str

def ensure_parquet_exists():
    if not os.path.exists(PARQUET_PATH):
        raise RuntimeError("telemetry.parquet not found. Run python generate_data.py first.")

def run_query(sql: str) -> pd.DataFrame:
    ensure_parquet_exists()
    con = duckdb.connect(database=":memory:")
    con.execute("INSTALL parquet;")
    con.execute("LOAD parquet;")
    con.execute(f"CREATE VIEW t AS SELECT * FROM read_parquet('{PARQUET_PATH}');")
    return con.execute(sql).df()

@app.get("/docs", include_in_schema=False)
def custom_docs():
    return get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title="CustomerLens Lite Docs",
        swagger_css_url="/static/swagger.css",
        swagger_ui_parameters={
            "defaultModelsExpandDepth": -1,
            "defaultModelExpandDepth": 2,
            "docExpansion": "none",
            "displayRequestDuration": True,
            "filter": True,
            "tryItOutEnabled": True,
            "persistAuthorization": True,
        },
    )

@app.get("/redoc", include_in_schema=False)
def custom_redoc():
    return get_redoc_html(
        openapi_url=app.openapi_url,
        title="CustomerLens Lite ReDoc",
    )

@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home():
    return """
<!doctype html>
<html>
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>CustomerLens Lite</title>
  <style>
    body {
      margin: 0;
      background: #0b1020;
      color: #e5e7eb;
      font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Arial;
    }
    .wrap {
      max-width: 980px;
      margin: 0 auto;
      padding: 56px 18px;
    }
    .card {
      background: rgba(15, 23, 42, 0.65);
      border: 1px solid rgba(148, 163, 184, 0.18);
      border-radius: 22px;
      padding: 28px;
      box-shadow: 0 0 0 rgba(0,0,0,0);
    }
    .badge {
      display: inline-block;
      padding: 6px 10px;
      border-radius: 999px;
      background: rgba(56,189,248,0.18);
      border: 1px solid rgba(56,189,248,0.25);
      color: #e5e7eb;
      font-weight: 600;
      font-size: 12px;
    }
    h1 {
      margin: 14px 0 8px;
      font-size: 40px;
      letter-spacing: -0.6px;
    }
    p {
      margin: 0 0 18px;
      color: #94a3b8;
      font-size: 16px;
      line-height: 1.6;
    }
    .grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 14px;
      margin-top: 18px;
    }
    .tile {
      padding: 16px;
      border-radius: 16px;
      border: 1px solid rgba(148, 163, 184, 0.18);
      background: rgba(2, 6, 23, 0.35);
    }
    .tile b {
      display: block;
      margin-bottom: 6px;
      color: #e5e7eb;
    }
    a.btn {
      display: inline-block;
      margin-top: 18px;
      padding: 12px 14px;
      border-radius: 14px;
      background: linear-gradient(90deg, rgba(56,189,248,0.75), rgba(167,139,250,0.75));
      color: #06101a;
      font-weight: 800;
      text-decoration: none;
    }
    .row {
      display: flex;
      gap: 12px;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
    }
    .muted { color: #94a3b8; font-size: 12px; }
    @media (max-width: 800px) { .grid { grid-template-columns: 1fr; } }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <div class="row">
        <span class="badge">Customer centric observability demo</span>
        <span class="muted">Parquet + DuckDB + FastAPI</span>
      </div>
      <h1>CustomerLens Lite</h1>
      <p>
        A tiny investigation engine that detects release regressions across high cardinality dimensions
        like customer_id, region, and service. Optimized for questions like:
        Which customers got worse after release v1.2, and why?
      </p>

      <div class="grid">
        <div class="tile"><b>Ingestion</b>At least once style ingestion with structured schema and idempotency ready event shape.</div>
        <div class="tile"><b>Storage</b>Columnar Parquet for efficient scans, designed to evolve into Iceberg style snapshots and compaction.</div>
        <div class="tile"><b>Queries</b>DuckDB SQL for fast p95 deltas, error rate deltas, and customer impact ranking.</div>
        <div class="tile"><b>Next</b>Streaming buffer, compaction service, and AI summaries for root cause style explanations.</div>
      </div>

      <a class="btn" href="/docs">Open API Docs</a>
      <a class="btn" href="/redoc" style="margin-left:10px; background: rgba(15,23,42,0.65); color:#e5e7eb; border:1px solid rgba(148,163,184,0.18);">Open ReDoc</a>
    </div>
  </div>
</body>
</html>
"""

@app.get("/regressions", tags=["Investigation"], summary="Detect release regressions across customer segments")
def regressions() -> Any:
    sql = """
    WITH base AS (
      SELECT
        tier,
        region,
        service,
        release,
        approx_quantile(latency_ms, 0.95) AS p95_latency,
        avg(CASE WHEN status_code >= 500 THEN 1 ELSE 0 END) AS error_rate,
        count(*) AS n
      FROM t
      GROUP BY 1,2,3,4
    ),
    joined AS (
      SELECT
        b.tier,
        b.region,
        b.service,
        b.p95_latency AS p95_v11,
        n.p95_latency AS p95_v12,
        b.error_rate AS err_v11,
        n.error_rate AS err_v12,
        b.n AS n_v11,
        n.n AS n_v12,
        (n.p95_latency - b.p95_latency) / NULLIF(b.p95_latency, 0) AS p95_delta_pct,
        (n.error_rate - b.error_rate) AS err_delta
      FROM base b
      JOIN base n
        ON b.tier = n.tier
       AND b.region = n.region
       AND b.service = n.service
      WHERE b.release = 'v1.1'
        AND n.release = 'v1.2'
    )
    SELECT *
    FROM joined
    WHERE n_v11 > 500 AND n_v12 > 500
    ORDER BY p95_delta_pct DESC
    LIMIT 10;
    """
    df = run_query(sql)
    return json.loads(df.to_json(orient="records"))

@app.get("/top_impacted_customers", tags=["Investigation"], summary="Rank customers by p95 latency regression")
def top_impacted_customers(limit: int = 10) -> Any:
    sql = f"""
    WITH per_cust AS (
      SELECT
        customer_id,
        tier,
        region,
        release,
        approx_quantile(latency_ms, 0.95) AS p95_latency,
        avg(CASE WHEN status_code >= 500 THEN 1 ELSE 0 END) AS error_rate,
        count(*) AS n
      FROM t
      WHERE service = 'checkout'
      GROUP BY 1,2,3,4
    ),
    j AS (
      SELECT
        a.customer_id,
        a.tier,
        a.region,
        a.p95_latency AS p95_v11,
        b.p95_latency AS p95_v12,
        a.error_rate AS err_v11,
        b.error_rate AS err_v12,
        a.n AS n_v11,
        b.n AS n_v12,
        (b.p95_latency - a.p95_latency) / NULLIF(a.p95_latency, 0) AS p95_delta_pct,
        (b.error_rate - a.error_rate) AS err_delta
      FROM per_cust a
      JOIN per_cust b
        ON a.customer_id = b.customer_id
       AND a.tier = b.tier
       AND a.region = b.region
      WHERE a.release = 'v1.1' AND b.release = 'v1.2'
    )
    SELECT *
    FROM j
    WHERE n_v11 > 200 AND n_v12 > 200
    ORDER BY p95_delta_pct DESC
    LIMIT {int(limit)};
    """
    df = run_query(sql)
    return json.loads(df.to_json(orient="records"))

@app.post("/ingest", tags=["Ingestion"], summary="Ingest a single telemetry event")
def ingest(event: IngestEvent):
    row = pa.Table.from_pydict({k: [v] for k, v in event.model_dump().items()})
    if os.path.exists(PARQUET_PATH):
        existing = pq.read_table(PARQUET_PATH)
        combined = pa.concat_tables([existing, row])
        pq.write_table(combined, PARQUET_PATH)
    else:
        pq.write_table(row, PARQUET_PATH)
    return {"status": "ok"}

@app.post("/ai_summary", tags=["AI"], summary="Generate an incident style explanation from regression output")
def ai_summary(payload: dict):
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        return {
            "note": "OPENAI_API_KEY not set. In the video, explain you would pass the regression JSON to an LLM to produce an incident-style summary."
        }

    prompt = f"""
You are an SRE assistant. Summarize the incident based on this regression output.
Be concise, technical, and include impacted segment and likely cause hypotheses.

Regression data:
{json.dumps(payload, indent=2)}
"""
    resp = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={
            "model": "gpt-4o-mini",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
        },
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    return {"summary": data["choices"][0]["message"]["content"]}