import pytest
from langchain_core.documents import Document

from app.rag.indexer import RepositoryIndexer
from app.rag.repository import RepositoryFile


class FakeGitHub:
    async def get_repository_file(
        self,
        owner: str,
        repo: str,
        path: str,
        branch: str = "main",
    ) -> str:
        return "def calculate_price(price):\n    return price"


class FakeRepositoryFetcher:
    def __init__(self):
        self.github = FakeGitHub()

    async def get_files(
        self,
        owner: str,
        repo: str,
        branch: str = "main",
    ):
        return [
            RepositoryFile(
                path="app/pricing.py",
                sha="sha-123",
                size=100,
                url=None,
            )
        ]


class FakeChunker:
    def chunk_file(
        self,
        file_path: str,
        content: str,
    ):
        class Chunk:
            def __init__(self):
                self.file_path = file_path
                self.content = content
                self.chunk_index = 0

        return [Chunk()]


class FakeVectorStore:
    def __init__(self):
        self.added_documents = []
        self.deleted_files = []

    def get_file_sha(
        self,
        file_path: str,
        repository: str,
        branch: str,
    ):
        return None

    def delete_file(
        self,
        file_path: str,
        repository: str | None = None,
        branch: str | None = None,
    ):
        self.deleted_files.append(file_path)

    def add_chunks(
        self,
        documents: list[Document],
    ):
        self.added_documents.extend(documents)


@pytest.mark.asyncio
async def test_incremental_indexer_indexes_new_file():
    vector_store = FakeVectorStore()

    indexer = RepositoryIndexer(
        repository_fetcher=FakeRepositoryFetcher(),
        chunker=FakeChunker(),
        vector_store=vector_store,
    )

    indexed_count = await indexer.index_repository(
        owner="test-owner",
        repo="test-repo",
        branch="main",
    )

    assert indexed_count == 1
    assert len(vector_store.added_documents) == 1

    document = vector_store.added_documents[0]

    assert document.metadata["file_path"] == "app/pricing.py"
    assert document.metadata["file_sha"] == "sha-123"


@pytest.mark.asyncio
async def test_incremental_indexer_skips_unchanged_file():
    class ExistingVectorStore(FakeVectorStore):
        def get_file_sha(
            self,
            file_path: str,
            repository: str,
            branch: str,
        ):
            return "sha-123"

    vector_store = ExistingVectorStore()

    indexer = RepositoryIndexer(
        repository_fetcher=FakeRepositoryFetcher(),
        chunker=FakeChunker(),
        vector_store=vector_store,
    )

    indexed_count = await indexer.index_repository(
        owner="test-owner",
        repo="test-repo",
        branch="main",
    )

    assert indexed_count == 0
    assert len(vector_store.added_documents) == 0
    assert len(vector_store.deleted_files) == 0