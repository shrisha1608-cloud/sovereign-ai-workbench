"""Numbered sources: how they are shown to a model, and how its citations are checked."""
import re
from dataclasses import asdict, dataclass
from typing import List, Optional

from app.rag.retrieval import Passage

@dataclass
class Source:
    number: int
    kind: str  # "document" or "record"
    title: str
    text: str
    document_id: Optional[str] = None
    filename: Optional[str] = None
    page: Optional[int] = None
    section: Optional[str] = None
    score: Optional[float] = None

    def as_citation(self) -> dict:
        data = asdict(self)
        data["excerpt"] = data.pop("text")[:600]
        return data

def document_source(number: int, p: Passage) -> Source:
    return Source(number, "document", f"{p.filename}, page {p.page}", p.content, p.document_id, p.filename, p.page,
                  p.section, p.score)

def _escape(text: str) -> str:
    """A source must not be able to close its own block or open another."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def render(sources: List[Source]) -> str:
    return "\n".join(f'<source id="{s.number}" title="{_escape(s.title).replace(chr(34), chr(39))}">{_escape(s.text)}</source>'
                     for s in sources)

_CITATION = re.compile(r"\[(\d+(?:\s*[,;]\s*\d+)*)\]")
_FILE_NAME = re.compile(r"[\w.\-()]+\.(?:pdf|docx?|xlsx?|csv|txt|png|jpe?g|db)\b", re.I)

def check_citations(text: str, sources: List[Source]) -> tuple:
    """Return (text without citations or file names that match no source, cited sources in order of use)."""
    by_number = {s.number: s for s in sources}
    known_files = {s.filename.lower() for s in sources if s.filename}
    cited = {}

    def keep_valid(match):
        numbers = [int(n) for n in re.findall(r"\d+", match.group(1))]
        valid = [n for n in numbers if n in by_number]
        for n in valid:
            cited.setdefault(n, by_number[n])
        return "".join(f"[{n}]" for n in valid)

    def keep_known(match):
        name = match.group(0)
        return name if any(name.lower() in known or known in name.lower() for known in known_files) else "[unknown file]"

    text = _FILE_NAME.sub(keep_known, _CITATION.sub(keep_valid, text))
    return text.strip(), list(cited.values())
