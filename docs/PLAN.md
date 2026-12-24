# Plan for phases 3 to 5

All items were built. See FINAL_REPORT.md for proof and open points.

## Phase 3: real AI
- One provider interface with real streaming: Ollama, or any OpenAI-compatible local server (llama.cpp, vLLM).
  No fallback text. A model that is off or missing gives HTTP 503 with the reason.
- Bundled MiniLM embedding model (ONNX). Vectors live in Qdrant: a server when `QDRANT_URL` is set,
  otherwise an on-disk folder. The database decides what a user may retrieve.
- Answers number the retrieved passages; the server keeps only citations that match one.
- Inspection and investigation call a model and validate its structured output.

## Phase 4: honest UI
- Every page reads the API. One API client, shared loading/empty/error states, mobile menu, keyboard access.
- Pages that only held marketing or sample data are removed and redirected.

## Phase 5: in this order
1. Evaluation set (30+ questions): retrieval hit rate, citation accuracy, correct refusals.
2. Recommendations need a manager's decision; only approval creates a work order.
3. Machine timeline joining telemetry, inspections, investigations, recommendations, work orders, documents.
4. Tool calling: the model picks read-only tools; every call is stored and shown.
5. Anomaly detection against a baseline a person marks as healthy, tested on labelled synthetic data.
6. Hash-chained audit log, background ingestion queue, Alembic migrations, CI.
