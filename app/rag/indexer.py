from langchain_core.documents import Document

from app.rag.chunker import CodeChunker
from app.rag.file_filter import should_index_file
from app.rag.repository import RepositoryFetcher
from app.rag.vector_store import CodeVectorStore


class RepositoryIndexer:
    """
    Incrementally indexes repository files into the vector store.

    A file is re-indexed only when its Git SHA has changed.
    """

    def __init__(
        self,
        repository_fetcher: RepositoryFetcher | None = None,
        vector_store: CodeVectorStore | None = None,
        chunker: CodeChunker | None = None,
    ) -> None:
        self.repository_fetcher = (
            repository_fetcher
            if repository_fetcher is not None
            else RepositoryFetcher()
        )

        self.vector_store = (
            vector_store
            if vector_store is not None
            else CodeVectorStore()
        )

        self.chunker = (
            chunker
            if chunker is not None
            else CodeChunker()
        )

    async def index_repository(
        self,
        owner: str,
        repo: str,
        branch: str = "main",
    ) -> int:
        """
        Incrementally index a GitHub repository.

        Returns:
            Number of files newly indexed or re-indexed.
        """

        files = await self.repository_fetcher.get_files(
            owner=owner,
            repo=repo,
            branch=branch,
        )

        repository_name = f"{owner}/{repo}"

        documents: list[Document] = []
        indexed_count = 0

        for repository_file in files:

            # Skip unsupported, binary, generated, or oversized files.
            if not should_index_file(
                path=repository_file.path,
                size=repository_file.size,
            ):
                continue

            current_sha = repository_file.sha

            # Check whether this exact version is already indexed.
            stored_sha = self.vector_store.get_file_sha(
                file_path=repository_file.path,
                repository=repository_name,
                branch=branch,
            )

            # File has not changed.
            if stored_sha == current_sha:
                continue

            # Remove old chunks when the file changed.
            if stored_sha is not None:
                self.vector_store.delete_file(
                    file_path=repository_file.path,
                    repository=repository_name,
                    branch=branch,
                )

            try:
                content = (
                    await self.repository_fetcher.github.get_repository_file(
                        owner=owner,
                        repo=repo,
                        path=repository_file.path,
                        branch=branch,
                    )
                )
            except (ValueError, UnicodeDecodeError):
                continue

            chunks = self.chunker.chunk_file(
                file_path=repository_file.path,
                content=content,
            )

            if not chunks:
                continue

            for chunk in chunks:
                documents.append(
                    Document(
                        page_content=chunk.content,
                        metadata={
                            "file_path": chunk.file_path,
                            "chunk_index": chunk.chunk_index,
                            "repository": repository_name,
                            "branch": branch,
                            "file_sha": current_sha,
                        },
                    )
                )

            indexed_count += 1

        # Add all new/re-indexed chunks to Chroma.
        self.vector_store.add_chunks(documents)

        return indexed_count