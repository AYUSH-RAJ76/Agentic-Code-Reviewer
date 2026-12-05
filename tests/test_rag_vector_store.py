from langchain_core.documents import Document

from app.rag.retriever import RepositoryRetriever
from app.rag.vector_store import CodeVectorStore


def test_vector_store_and_retriever(tmp_path):
    store = CodeVectorStore(
        persist_directory=str(tmp_path),
        collection_name="test_repository",
    )

    documents = [
        Document(
            page_content="""
            def calculate_price(price, discount):
                return price * (1 - discount)
            """,
            metadata={
                "file_path": "app/pricing.py",
                "chunk_index": 0,
            },
        ),
        Document(
            page_content="""
            def authenticate_user(token):
                return validate_token(token)
            """,
            metadata={
                "file_path": "app/auth.py",
                "chunk_index": 0,
            },
        ),
    ]

    store.add_chunks(documents)

    retriever = RepositoryRetriever(
        vector_store=store,
    )

    results = retriever.retrieve(
        "price discount calculation",
        k=1,
    )

    assert len(results) == 1
    assert results[0].metadata["file_path"] == "app/pricing.py"