# Progress

## Done
- Phases 1 and 2 (approved)
- Phase 3: providers with streaming, bundled embeddings, Qdrant, checked citations, vision inspection, investigation
- Phase 4: every page rebuilt on the API, sample data removed, browser check in e2e/run.py
- Phase 5: evaluation set, approval and work orders, timeline, tool calling, anomaly detection, signed audit log,
  background ingestion, migrations, CI

## Next
- Nothing open. See FINAL_REPORT.md for what still has to be verified.

## Blocked in the build environment
- Docker Hub is not reachable: `docker compose up` and a real Qdrant server could not be run here.
- No Ollama and no language model: running a downloaded llama.cpp server with Qwen3 0.6B was
  blocked by the session's permission system. Not worked around. Live answers are NOT VERIFIED.
- GitHub Actions cannot run here. The same commands were run by hand, apart from the containers job.
