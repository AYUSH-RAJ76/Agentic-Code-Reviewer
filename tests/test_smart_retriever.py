from langchain_core.documents import Document

from app.rag.smart_retriever import SmartRepositoryRetriever


class FakePRRetriever:
    def retrieve(
        self,
        diff: str,
        k: int = 5,
    ) -> list[Document]:
        return [
            Document(
                page_content="def calculate_price(price, discount):",
                metadata={
                    "file_path": "app/pricing.py",
                    "chunk_index": 0,
                },
            ),
            Document(
                page_content="def apply_discount(price, discount):",
                metadata={
                    "file_path": "app/discount.py",
                    "chunk_index": 0,
                },
            ),
        ]


def test_smart_retriever_returns_relevant_documents():
    retriever = SmartRepositoryRetriever(
        pr_retriever=FakePRRetriever()
    )

    results = retriever.retrieve(
        diff="+ discount = max(0, discount)",
        changed_files=["app/pricing.py"],
        k=5,
    )

    assert len(results) == 2
    assert results[0].metadata["file_path"] == "app/pricing.py"


def test_smart_retriever_removes_duplicates():
    class DuplicateRetriever:
        def retrieve(
            self,
            diff: str,
            k: int = 5,
        ) -> list[Document]:
            return [
                Document(
                    page_content="pricing code",
                    metadata={
                        "file_path": "app/pricing.py",
                        "chunk_index": 0,
                    },
                ),
                Document(
                    page_content="pricing code duplicate",
                    metadata={
                        "file_path": "app/pricing.py",
                        "chunk_index": 0,
                    },
                ),
            ]

    retriever = SmartRepositoryRetriever(
        pr_retriever=DuplicateRetriever()
    )

    results = retriever.retrieve(
        diff="+ pricing change",
        k=5,
    )

    assert len(results) == 1