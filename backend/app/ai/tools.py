"""What a model may look up. Every tool only reads, and only what the user may read."""
import json
from dataclasses import dataclass, field
from typing import Callable, Dict, Iterator, List, Optional, Set, Tuple

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from app.ai.evidence import Source, document_source, render
from app.ai.providers import ToolCall, get_provider
from app.core.config import settings
from app.database.models import Machine
from app.rag.retrieval import search_passages
from app.services.machine_records import inspection_records, sensor_records, work_records

MAX_ROUNDS = 5
MAX_CALLS_PER_ROUND = 4

@dataclass
class Context:
    db: Session
    user: dict
    document_ids: Optional[Set[str]]
    sources: List[Source] = field(default_factory=list)

    def add(self, title: str, text: str) -> Source:
        self.sources.append(Source(len(self.sources) + 1, "record", title, text))
        return self.sources[-1]

class ToolError(Exception):
    """Told to the model, so that it can try something else."""

class SearchArguments(BaseModel):
    query: str = Field(min_length=1, max_length=500, description="What to look for, in plain words")

class MachineArguments(BaseModel):
    machine_code: str = Field(min_length=1, max_length=50, description="The machine's code, for example PUMP-7")

def _machine(ctx: Context, code: str) -> Machine:
    machine = ctx.db.query(Machine).filter(Machine.machine_code == code.strip().upper()).first()
    if not machine:
        known = [m.machine_code for m in ctx.db.query(Machine).order_by(Machine.machine_code).limit(30)]
        raise ToolError(f"There is no machine '{code}'. Known machines: {', '.join(known) or 'none'}")
    return machine

def _search_documents(ctx: Context, args: SearchArguments) -> List[Source]:
    known = {s.text for s in ctx.sources}
    found = []
    for p in search_passages(ctx.db, ctx.user, args.query, top_k=5, document_ids=ctx.document_ids):
        if p.score >= settings.MIN_EVIDENCE_SCORE and p.content not in known:
            ctx.sources.append(document_source(len(ctx.sources) + 1, p))
            found.append(ctx.sources[-1])
    return found

def _get_machine(ctx: Context, args: MachineArguments) -> List[Source]:
    m = _machine(ctx, args.machine_code)
    return [ctx.add(f"Machine {m.machine_code}", f"{m.name}. Type: {m.category}. Department: {m.department or 'not recorded'}. "
                                                 f"Location: {m.location or 'not recorded'}.")]

def _records(read: Callable) -> Callable:
    def run(ctx: Context, args: MachineArguments) -> List[Source]:
        return [ctx.add(title, text) for title, text in read(ctx.db, _machine(ctx, args.machine_code))]
    return run

@dataclass
class Tool:
    description: str
    arguments: type
    run: Callable[[Context, BaseModel], List[Source]]

TOOLS: Dict[str, Tool] = {
    "search_documents": Tool("Search manuals, reports and tables for passages about a topic.", SearchArguments, _search_documents),
    "get_machine": Tool("Get the name, type and location of a machine.", MachineArguments, _get_machine),
    "get_work_history": Tool("Get recent work orders and maintenance records of a machine.", MachineArguments, _records(work_records)),
    "get_inspections": Tool("Get recent picture inspections of a machine.", MachineArguments, _records(inspection_records)),
    "get_sensor_data": Tool("Get a summary of the latest sensor data of a machine.", MachineArguments, _records(sensor_records)),
}

def tool_schemas() -> List[dict]:
    return [{"name": name, "description": t.description, "parameters": t.arguments.model_json_schema()} for name, t in TOOLS.items()]

def _run_call(ctx: Context, call: ToolCall) -> Tuple[dict, str]:
    """Return (trace entry, text for the model)."""
    entry = {"name": call.name[:100], "arguments": call.arguments, "status": "FAILED", "sources": []}
    tool = TOOLS.get(call.name)
    try:
        if not tool:
            raise ToolError(f"There is no tool '{call.name[:50]}'. Available: {', '.join(TOOLS)}")
        found = tool.run(ctx, tool.arguments.model_validate(call.arguments))
    except ValidationError:
        entry["summary"] = f"Wrong arguments. Expected: {json.dumps(tool.arguments.model_json_schema()['required'])}"
        return entry, f"Error: {entry['summary']}"
    except ToolError as e:
        entry["summary"] = str(e)
        return entry, f"Error: {e}"
    entry |= {"status": "SUCCESS", "sources": [s.number for s in found],
              "summary": f"{len(found)} source(s)" if found else "Nothing found"}
    return entry, render(found) or "Nothing found."

def run_agent(ctx: Context, messages: List[dict], trace: List[dict]) -> Iterator[dict]:
    """Let the model call tools until it answers. Yields text, discard and tool events; fills `trace`.

    Text that is followed by a tool call was the model thinking aloud, so it is discarded.
    """
    for round_number in range(MAX_ROUNDS + 1):
        last = round_number == MAX_ROUNDS
        if last:
            messages.append({"role": "user", "content": "Answer now with what you have found."})
        text, calls = "", []
        for part in get_provider().stream(messages, tools=None if last else tool_schemas()):
            if isinstance(part, ToolCall):
                calls.append(part)
            else:
                text += part
                yield {"type": "text", "text": part}
        if not calls:
            return
        if text:
            yield {"type": "discard"}
        calls = calls[:MAX_CALLS_PER_ROUND]
        for i, call in enumerate(calls):
            call.id = call.id or f"call_{round_number}_{i}"
        messages.append({"role": "assistant", "content": text, "tool_calls": calls})
        for call in calls:
            entry, result = _run_call(ctx, call)
            trace.append(entry)
            yield {"type": "tool", **entry}
            messages.append({"role": "tool", "content": result, "tool_name": call.name, "tool_call_id": call.id})
