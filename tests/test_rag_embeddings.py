from app.rag.embeddings import CodeEmbeddingService


def test_embedding_service():
    service = CodeEmbeddingService()

    vector = service.embed_text(
        "def calculate_price(price, discount):"
    )

    assert isinstance(vector, list)
    assert len(vector) > 0
    assert all(isinstance(value, float) for value in vector)