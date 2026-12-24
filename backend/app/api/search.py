from dataclasses import asdict
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.security import get_current_user_payload
from app.database.session import get_db
from app.rag.retrieval import search_passages

router = APIRouter(prefix="/api/search", tags=["Search"])

@router.get("")
def search_documents(
    q: str = Query(..., min_length=1, max_length=4000),
    department: Optional[str] = Query(None),
    top_k: int = Query(5, ge=1, le=20),
    user: dict = Depends(get_current_user_payload),
    db: Session = Depends(get_db)
):
    """Search by meaning in the documents this user may read. `department` only narrows the search."""
    results = [asdict(p) for p in search_passages(db, user, q, top_k=top_k, department=department)]
    return {"query": q, "total_results": len(results), "results": results}
