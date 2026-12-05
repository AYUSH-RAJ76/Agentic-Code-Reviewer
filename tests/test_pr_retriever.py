from langchain_core.documents import Document

from app.rag.pr_retriever import PRRelevantCodeRetriever


class FakeRetriever:
    def retrieve(self, query: str, k: int = 5):
        assert "calculate_price" in query

        return [
            Document(
                page_content=(
                    "def calculate_price(price, discount):\n"
                    "    return price * (1 - discount)"
                ),
                metadata={
                    "file_path": "app/pricing.py",
                    "chunk_index": 0,
                },
            )
        ]


def test_pr_relevant_code_retriever():
    retriever = PRRelevantCodeRetriever(
        retriever=FakeRetriever()
    )

    diff = """
diff --git a/app/pricing.py b/app/pricing.py
index 123..456 100644
--- a/app/pricing.py
+++ b/app/pricing.py
@@ -1,3 +1,4 @@
 def calculate_price(price, discount):
+    discount = max(0, discount)
     return price * (1 - discount)
"""

    results = retriever.retrieve(
        diff=diff,
        k=5,
    )

    assert len(results) == 1
    assert results[0].metadata["file_path"] == "app/pricing.py"


def test_empty_diff_returns_no_results():
    retriever = PRRelevantCodeRetriever(
        retriever=FakeRetriever()
    )

    results = retriever.retrieve(
        diff="",
        k=5,
    )

    assert results == []


def test_diff_metadata_is_removed():
    query = PRRelevantCodeRetriever._build_query(
        """
diff --git a/app/test.py b/app/test.py
index 123..456 100644
--- a/app/test.py
+++ b/app/test.py
@@ -1,2 +1,3 @@
 def hello():
+    return "hello"
"""
    )

    assert "diff --git" not in query
    assert "index 123" not in query
    assert "return \"hello\"" in query