"""The assistants a user can choose. They differ in instructions, nothing else."""

AGENTS = {
    "engineering": {
        "name": "Engineering Assistant",
        "description": "Answers engineering and maintenance questions from your documents.",
        "instruction": "Give practical engineering answers. State limits with their units.",
    },
    "documents": {
        "name": "Document Assistant",
        "description": "Summarises and compares what your documents say.",
        "instruction": "Summarise or compare what the sources say. Point out where they disagree.",
    },
    "compliance": {
        "name": "Compliance Assistant",
        "description": "Checks a question against the rules and limits in your documents.",
        "instruction": "Name the rule or limit in the sources that applies and whether the described situation meets it. "
                       "Say what must be checked by a person.",
    },
}
DEFAULT_AGENT = "engineering"
