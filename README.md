# Sovereign AI Workbench

An on-premise workbench for industrial documents and machine records. It answers
questions from your own manuals with a language model on your own server, shows the
passage behind each statement, and keeps people in charge of maintenance decisions.

## What it does
- **Documents:** PDF, Word, Excel, CSV, text and pictures, scanned pages included. Indexed in the background.
- **Search:** by meaning, with an embedding model that ships with the code.
- **AI workbench:** streamed answers with citations that are checked against the passages really found. It says so when they are not enough. Optionally the model chooses its own look-ups, and every one is shown.
- **Picture inspection and investigations:** by local models, always marked as suggestions.
- **Work:** a suggestion becomes a work order only after a manager approves it.
- **Machines:** one timeline of sensor data, inspections, investigations, work and documents. Anomalies are measured against a recording you marked as healthy.
- **Control:** approved accounts, access by department and classification, and a signed audit log that shows tampering.

## Start with Docker
```bash
cp .env.example .env     # set JWT_SECRET and POSTGRES_PASSWORD, see the comments inside
docker compose up --build -d
docker compose exec backend python -m app.create_admin you@company.com
docker compose exec ollama ollama pull qwen2.5
docker compose exec ollama ollama pull llava
```
Open http://localhost:3000. Only this port is published. It serves plain HTTP: put a
TLS reverse proxy in front before other machines use it.

## Start without Docker
Needs Python 3.12+ (tested on 3.13), Node.js 20.9+, Tesseract for scanned text, and
[Ollama](https://ollama.com) or another local model server for answers.
```bash
cp .env.example .env                       # set JWT_SECRET
cd backend && pip install -r requirements.txt
python -m app.create_admin you@company.com
python -m uvicorn app.main:app --port 8000
```
```bash
cd frontend && npm ci && npm run build && npm start
```
If the backend is not on `localhost:8000`, set `BACKEND_URL` before `npm run build`.

## Check it
```bash
cd backend && python -m pytest -q          # all backend tests
python -m evals.run --with-model           # quality of search and of your model's answers
cd .. && python e2e/run.py                 # every page in a real browser (needs playwright)
```

## More
- [Models, and using them without internet](docs/MODELS.md)
- [Deployment, upgrades and backups](docs/deployment.md)
- [Security](docs/security.md)
- [How it is built](docs/ARCHITECTURE.md)
- [Evaluation results](backend/evals/RESULTS.md)

MIT License.
