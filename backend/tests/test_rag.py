from app.services.embedding_service import EmbeddingService

def similarity(a, b):
    return sum(x * y for x, y in zip(EmbeddingService.embed_text(a), EmbeddingService.embed_text(b)))

def test_embeddings_carry_meaning():
    assert len(EmbeddingService.embed_text("x")) == 384
    related = similarity("How hot may the bearing get?", "Maximum temperature of the roller bearing")
    unrelated = similarity("How hot may the bearing get?", "Invoices are paid within thirty days")
    assert related > unrelated + 0.3

def test_batches_give_the_same_vectors_as_single_texts():
    import numpy as np
    texts = ["short", "a much longer sentence about pumps and valves " * 5, "PUMP-7"]
    [batch] = EmbeddingService.embed_batches(texts)
    for text, vector in zip(texts, batch):
        assert np.dot(vector, EmbeddingService.embed_text(text)) > 0.9999
