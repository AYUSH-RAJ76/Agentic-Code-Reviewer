from app.rag.chunker import CodeChunker


def test_code_chunker():
    code = """
def calculate_price(base_price, discount):
    if discount < 0:
        raise ValueError("Invalid discount")

    return base_price * (1 - discount)


def calculate_tax(price, tax_rate):
    return price * tax_rate
"""

    chunker = CodeChunker(
        chunk_size=100,
        chunk_overlap=20,
    )

    chunks = chunker.chunk_file(
        file_path="app/pricing.py",
        content=code,
    )

    assert len(chunks) > 0
    assert chunks[0].file_path == "app/pricing.py"
    assert chunks[0].chunk_index == 0
    assert all(chunk.content for chunk in chunks)