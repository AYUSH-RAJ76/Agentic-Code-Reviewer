from langchain_core.documents import Document

from app.rag.retriever import RepositoryRetriever


class PRRelevantCodeRetriever:
    """
    Retrieves repository code that is semantically relevant
    to the current pull request diff.
    """

    def __init__(
        self,
        retriever: RepositoryRetriever | None = None,
    ) -> None:
        self.retriever = (
            retriever
            if retriever is not None
            else RepositoryRetriever()
        )

    def retrieve(
        self,
        diff: str,
        k: int = 5,
    ) -> list[Document]:
        if not diff.strip():
            return []

        query = self._build_query(diff)

        if not query:
            return []

        return self.retriever.retrieve(
            query=query,
            k=k,
        )

    @staticmethod
    def _build_query(diff: str) -> str:
        """
        Convert a PR diff into a semantic retrieval query.

        Keeps:
        - Added lines
        - Removed lines
        - Unchanged context lines

        Removes Git diff metadata.
        """

        lines: list[str] = []

        for line in diff.splitlines():
            # Ignore diff metadata.
            if line.startswith("diff --git"):
                continue

            if line.startswith("index "):
                continue

            if line.startswith("---"):
                continue

            if line.startswith("+++"):
                continue

            if line.startswith("@@"):
                continue

            # Added line.
            if line.startswith("+"):
                lines.append(line[1:])
                continue

            # Removed line.
            if line.startswith("-"):
                lines.append(line[1:])
                continue

            # Unchanged/context line.
            if line.startswith(" "):
                lines.append(line[1:])
                continue

            # Also keep ordinary non-prefixed lines.
            if line.strip():
                lines.append(line)

        query = "\n".join(lines).strip()

        # Avoid sending an unnecessarily large retrieval query.
        return query[:8000]