import os
from typing import Any, Dict, List

from tokenizers import Tokenizer

from app.services.embedding_service import MODEL_DIR

class TextChunker:
    """Splits pages into overlapping chunks that fit the embedding model.

    Sizes are in the model's own tokens. The model ignores everything after 256
    tokens, so a longer chunk would have a tail that search can never find.
    """
    _tokenizer = None
    MAX_CHARACTERS = 4000  # a "word" of any length can be a single token

    def __init__(self, chunk_size: int = 120, chunk_overlap: int = 25):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        if TextChunker._tokenizer is None:
            tokenizer = Tokenizer.from_file(os.path.join(MODEL_DIR, "tokenizer.json"))
            tokenizer.no_truncation()
            tokenizer.no_padding()
            TextChunker._tokenizer = tokenizer

    def _split(self, text: str) -> List[str]:
        offsets = self._tokenizer.encode(text, add_special_tokens=False).offsets
        if not offsets:
            return []
        pieces = []
        for start in range(0, len(offsets), self.chunk_size - self.chunk_overlap):
            window = offsets[start:start + self.chunk_size]
            begin, end = window[0][0], window[-1][1]
            # do not cut words in half
            while begin > 0 and not text[begin - 1].isspace() and window[0][0] - begin < 40:
                begin -= 1
            while end < len(text) and not text[end].isspace() and end - window[-1][1] < 40:
                end += 1
            piece = text[begin:end].strip()
            pieces += [piece[i:i + self.MAX_CHARACTERS] for i in range(0, len(piece), self.MAX_CHARACTERS)]
            if start + self.chunk_size >= len(offsets):
                break
        return pieces

    def chunk_document_pages(self, pages: List[Dict[str, Any]], doc_id: str, filename: str) -> List[Dict[str, Any]]:
        chunks = []
        for page in pages:
            for piece in self._split(page["content"]):
                chunks.append({
                    "document_id": doc_id,
                    "filename": filename,
                    "chunk_index": len(chunks),
                    "page_number": page["page_number"],
                    "section_title": page["section_title"],
                    "content": piece
                })
        return chunks
