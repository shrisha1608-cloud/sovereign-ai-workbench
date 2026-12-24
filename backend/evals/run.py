"""Measures retrieval, citations and refusals on a fixed question set.

    python -m evals.run                 search only, no language model needed
    python -m evals.run --with-model    also asks the model configured in .env

The corpus is synthetic: twelve invented plant documents, 32 questions they answer
and 12 they do not. Good numbers here do not prove good numbers on your manuals.
"""
import argparse
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOP_K = 6

def percent(part: int, whole: int) -> str:
    return f"{part}/{whole} ({100 * part / whole:.0f}%)" if whole else "none"

def evaluate(with_model: bool) -> dict:
    from app.ai.chat import RULES, find_sources, finish
    from app.ai.agents import AGENTS
    from app.ai.evidence import render
    from app.ai.providers import get_provider
    from app.core.config import settings
    from app.database.models import Document, User
    from app.database.migrate import upgrade
    from app.database.session import SessionLocal
    from app.rag.retrieval import search_passages
    from app.rag.vector_store import vector_store
    from app.services.ingestion_service import IngestionService

    upgrade()
    db = SessionLocal()
    owner = User(email="eval@localhost", hashed_password="-", full_name="Eval", role="ADMIN", department="Eval")
    db.add(owner)
    db.commit()
    user = {"user_id": owner.id, "role": "ADMIN", "department": "Eval"}
    corpus = os.path.join(HERE, "corpus")
    for name in sorted(os.listdir(corpus)):
        path = os.path.join(corpus, name)
        doc = Document(filename=name, filepath=path, mime_type="text/plain", size_bytes=os.path.getsize(path),
                       department="Eval", security_classification="INTERNAL", owner_id=owner.id)
        db.add(doc)
        IngestionService.process_document(db, doc)

    with open(os.path.join(HERE, "questions.json")) as f:
        questions = json.load(f)
    rows = []
    for q in questions:
        row = {**q, "rank": None}
        found = search_passages(db, user, q["question"], top_k=TOP_K)
        row["best_score"] = found[0].score if found else 0
        if q["document"]:
            hits = [i for i, p in enumerate(found, 1) if p.filename == q["document"] and q["must_contain"].lower() in p.content.lower()]
            row["rank"] = hits[0] if hits else None
        sources = find_sources(db, user, q["question"], [], None)
        row["refused_by_search"] = not sources
        if with_model and sources:
            text = get_provider().complete([
                {"role": "system", "content": RULES.format(instruction=AGENTS["engineering"]["instruction"])},
                {"role": "user", "content": f"Sources:\n{render(sources)}\n\nQuestion: {q['question']}"}])
            result = finish(text, sources)
            row |= {"status": result["status"], "answer": result["answer"]}
            invalid = [n for n in re.findall(r"\[(\d+)\]", text) if int(n) not in {s.number for s in sources}]
            row["invented_citations"] = len(invalid)
            if q["document"]:
                needle = q["must_contain"].lower()
                row["cites_the_right_passage"] = any(needle in s["excerpt"].lower() for s in result["citations"])
                row["answer_has_the_fact"] = needle in result["answer"].lower()
        elif with_model:
            row["status"] = "insufficient"
        rows.append(row)
    passages = vector_store.count()
    db.close()
    vector_store.close()

    answerable = [r for r in rows if r["document"]]
    unanswerable = [r for r in rows if not r["document"]]
    n = len(answerable)
    summary = {
        "questions": len(rows),
        "passages in the index": passages,
        "minimum evidence score": settings.MIN_EVIDENCE_SCORE,
        "right passage ranked first": percent(sum(r["rank"] == 1 for r in answerable), n),
        "right passage in the first 3": percent(sum((r["rank"] or 99) <= 3 for r in answerable), n),
        f"right passage in the {TOP_K} shown to the model": percent(sum(r["rank"] is not None for r in answerable), n),
        "answerable, wrongly refused by search": percent(sum(r["refused_by_search"] for r in answerable), n),
        "unanswerable, refused by search alone": percent(sum(r["refused_by_search"] for r in unanswerable), len(unanswerable)),
    }
    if with_model:
        answered = [r for r in answerable if r["status"] != "insufficient"]
        summary |= {
            "model": settings.TEXT_MODEL,
            "answer contains the expected fact": percent(sum(r.get("answer_has_the_fact", False) for r in answerable), n),
            "answers that cite the right passage": percent(sum(r["cites_the_right_passage"] for r in answered), len(answered)),
            "answers without any citation": percent(sum(r["status"] == "unverified" for r in answered), len(answered)),
            "citations invented by the model (removed)": sum(r.get("invented_citations", 0) for r in rows),
            "answerable, wrongly refused": percent(n - len(answered), n),
            "unanswerable, correctly refused": percent(sum(r["status"] == "insufficient" for r in unanswerable), len(unanswerable)),
        }
    return {"summary": summary, "rows": rows}

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--with-model", action="store_true")
    parser.add_argument("--details", action="store_true", help="print every question")
    parser.add_argument("--output", help="write the full result as JSON")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="sovereign-eval-") as tmp:
        os.environ |= {"DATABASE_URL": f"sqlite:///{tmp}/eval.db", "STORAGE_PATH": f"{tmp}/uploads",
                       "QDRANT_URL": "", "QDRANT_PATH": f"{tmp}/qdrant", "JWT_SECRET": "evaluation-only-" * 3}
        from app.core.errors import ServiceError
        try:
            result = evaluate(args.with_model)
        except ServiceError as e:
            print(f"The evaluation could not run: {e.message}", file=sys.stderr)
            return 1
    if args.details:
        for r in result["rows"]:
            print(f"{r['id']} rank={r['rank']} best={r['best_score']:.2f} refused={r['refused_by_search']} {r.get('status', '')} {r['question']}")
        print()
    for key, value in result["summary"].items():
        print(f"{key:48} {value}")
    if args.output:
        with open(args.output, "w") as f:
            json.dump(result, f, indent=1)
    return 0

if __name__ == "__main__":
    sys.exit(main())
