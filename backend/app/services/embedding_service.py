"""Text embeddings from the MiniLM model that ships in backend/models."""
import hashlib
import os
import threading
from itertools import batched
from typing import Iterable, Iterator, List

import numpy as np
import onnxruntime
from tokenizers import Tokenizer

MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                         "models", "all-MiniLM-L6-v2")
MODEL_NAME = "all-MiniLM-L6-v2"
MODEL_SHA256 = "afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1"
DIMENSIONS = 384
MAX_TOKENS = 256
BATCH_SIZE = 32

class EmbeddingService:
    _session = None
    _tokenizer = None
    _lock = threading.Lock()

    @classmethod
    def _load(cls):
        with cls._lock:
            if cls._session is None:
                path = os.path.join(MODEL_DIR, "model.onnx")
                with open(path, "rb") as f:
                    if hashlib.file_digest(f, "sha256").hexdigest() != MODEL_SHA256:
                        raise RuntimeError(f"{path} is not the expected model file. Restore it from the release.")
                tokenizer = Tokenizer.from_file(os.path.join(MODEL_DIR, "tokenizer.json"))
                tokenizer.enable_truncation(MAX_TOKENS)
                tokenizer.no_padding()
                cls._tokenizer = tokenizer
                cls._session = onnxruntime.InferenceSession(path, providers=["CPUExecutionProvider"])
        return cls._session, cls._tokenizer

    @classmethod
    def _embed(cls, text: str) -> np.ndarray:
        """One text at a time: the quantised model rounds a whole batch together, so
        batching would make a vector depend on the texts next to it."""
        session, tokenizer = cls._load()
        encoded = tokenizer.encode(text)
        ids = np.array([encoded.ids], dtype=np.int64)
        hidden = session.run(None, {
            "input_ids": ids, "attention_mask": np.ones_like(ids), "token_type_ids": np.zeros_like(ids)})[0]
        pooled = hidden[0].mean(axis=0)
        return pooled / np.linalg.norm(pooled)

    @classmethod
    def embed_batches(cls, texts: Iterable[str]) -> Iterator[List[List[float]]]:
        """Yield normalised vectors in groups of BATCH_SIZE, so that callers can store them as they go."""
        for group in batched(texts, BATCH_SIZE):
            yield [cls._embed(text).tolist() for text in group]

    @classmethod
    def embed_text(cls, text: str) -> List[float]:
        return cls._embed(text).tolist()
