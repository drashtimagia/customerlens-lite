# CustomerLens Lite

Customer-centric observability demo that detects release regressions across high-cardinality dimensions like customer_id, region, and service.

Built to explore modern telemetry architecture inspired by systems like Firetiger.

## 🚀 Features

- Structured telemetry ingestion (FastAPI)
- Columnar storage (Parquet)
- Fast analytical queries (DuckDB)
- Release-aware regression detection (p95 + error rate deltas)
- Customer impact ranking
- Optional AI incident-style summaries
- Open format storage designed to evolve into Iceberg-style tables

## 🧠 Architecture

Producers → Ingestion API → Parquet (Columnar) → DuckDB Queries → Investigation Layer → AI Summary

## 🛠 Tech Stack

- Python
- FastAPI
- DuckDB
- Parquet
- PyArrow
- Swagger UI (custom themed)

## ▶️ Run Locally

```bash
pip install -r requirements.txt
python generate_data.py
uvicorn app:app --reload