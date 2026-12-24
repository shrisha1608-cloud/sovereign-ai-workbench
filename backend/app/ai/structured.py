"""Asks a model for JSON of a given shape and checks what comes back."""
from typing import List, Type, TypeVar

from pydantic import BaseModel, ValidationError

from app.ai.providers import get_provider
from app.core.errors import ModelOutputError

T = TypeVar("T", bound=BaseModel)

def ask_for(shape: Type[T], messages: List[dict], model: str) -> T:
    text = get_provider().complete(messages, model=model, schema=shape.model_json_schema())
    try:
        return shape.model_validate_json(text)
    except ValidationError:
        raise ModelOutputError(f"The model '{model}' did not return a usable result. Try again or choose another model.")
