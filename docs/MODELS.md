# Models

| Job | Model | Where it comes from |
|---|---|---|
| Document search | all-MiniLM-L6-v2 (int8) | Ships in `backend/models`. Nothing to fetch. |
| Answers, investigations | `TEXT_MODEL`, default `qwen2.5:latest` | Your local model server |
| Picture inspection | `VISION_MODEL`, default `llava:latest` | Your local model server |

The backend never downloads a model. If one is missing, the page names it and
the command that installs it.

## Fetch the models once

With internet access:

```bash
docker compose up -d ollama
docker compose exec ollama ollama pull qwen2.5
docker compose exec ollama ollama pull llava
docker compose exec ollama ollama list
```

Without Docker, run `ollama pull qwen2.5` and `ollama pull llava` on the machine that runs Ollama.

## Move them to a machine without internet

On the connected machine, after the pulls above:

```bash
docker compose cp ollama:/root/.ollama/models ./ollama-models
docker save -o images.tar $(docker compose config --images)
```

Copy the project folder, `ollama-models` and `images.tar` to the other machine. There:

```bash
docker load -i images.tar
docker compose up -d --no-build
docker compose cp ./ollama-models ollama:/root/.ollama/
docker compose restart ollama
docker compose exec ollama ollama list
```

## Choose other models

An administrator can switch between installed models on the Models page. The text
model must support tool calling for the "Agent" mode of the workbench.

With llama.cpp instead of Ollama, start `llama-server -m model.gguf --jinja --port 8080`
and set `AI_PROVIDER=llama_cpp`, `AI_BASE_URL=http://localhost:8080` and
`TEXT_MODEL` to the name that `/v1/models` reports.

## Known limit

The search model was trained mainly on English and reads 256 tokens at a time,
so documents are split into passages of about 120 tokens. After replacing it,
run `python -m app.reindex`.
