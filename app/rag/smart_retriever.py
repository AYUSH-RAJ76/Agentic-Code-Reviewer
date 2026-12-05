from langchain_core.documents import Document

from app.rag.pr_retriever import PRRelevantCodeRetriever


class SmartRepositoryRetriever:
    """
    Retrieves repository context using semantic similarity
    while prioritizing files directly changed by the PR.
    """

    def __init__(
        self,
        pr_retriever: PRRelevantCodeRetriever | None = None,
    ) -> None:
        self.pr_retriever = (
            pr_retriever
            if pr_retriever is not None
            else PRRelevantCodeRetriever()
        )

    def retrieve(
        self,
        diff: str,
        changed_files: list[str] | None = None,
        k: int = 5,
    ) -> list[Document]:
        """
        Retrieve relevant repository documents.

        Changed files receive priority, while semantic
        similarity remains the main retrieval mechanism.
        """

        if not diff.strip():
            return []

        if k <= 0:
            return []

        changed_files = changed_files or []

        # Retrieve more candidates than we finally need.
        # This gives changed files a chance to be promoted.
        candidate_k = max(k * 3, k)

        semantic_results = self.pr_retriever.retrieve(
            diff=diff,
            k=candidate_k,
        )

        seen: set[tuple[str, int]] = set()
        changed_results: list[Document] = []
        other_results: list[Document] = []

        changed_file_set = set(changed_files)

        for document in semantic_results:
            file_path = document.metadata.get(
                "file_path",
                "unknown",
            )

            chunk_index = document.metadata.get(
                "chunk_index",
                0,
            )

            key = (
                file_path,
                chunk_index,
            )

            if key in seen:
                continue

            seen.add(key)

            if file_path in changed_file_set:
                changed_results.append(document)
            else:
                other_results.append(document)

        # Changed files first, then semantically related files.
        results = changed_results + other_results

        return results[:k]