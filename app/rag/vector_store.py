from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document

from app.rag.embeddings import CodeEmbeddingService


class CodeVectorStore:
    def __init__(
        self,
        persist_directory: str = "./data/chroma",
        collection_name: str = "repository_code",
    ) -> None:
        Path(persist_directory).mkdir(
            parents=True,
            exist_ok=True,
        )

        embedding_service = CodeEmbeddingService()

        self.store = Chroma(
            collection_name=collection_name,
            embedding_function=embedding_service.embeddings,
            persist_directory=persist_directory,
        )

    def add_chunks(
        self,
        documents: list[Document],
    ) -> None:
        if not documents:
            return

        ids = []

        for document in documents:
            file_path = document.metadata.get(
                "file_path",
                "unknown",
            )
            chunk_index = document.metadata.get(
                "chunk_index",
                0,
            )

            repository = document.metadata.get(
                "repository",
                "unknown",
            )

            branch = document.metadata.get(
                "branch",
                "main",
            )

            file_sha = document.metadata.get(
                "file_sha",
                "",
            )

            document_id = (
                f"{repository}:{branch}:"
                f"{file_path}:{file_sha}:{chunk_index}"
            )

            ids.append(document_id)

        self.store.add_documents(
            documents=documents,
            ids=ids,
        )

    def delete_file(
        self,
        file_path: str,
        repository: str | None = None,
        branch: str | None = None,
    ) -> None:
        where: dict = {
            "file_path": file_path,
        }

        if repository is not None:
            where["repository"] = repository

        if branch is not None:
            where["branch"] = branch

        existing = self.store.get(
            where=where,
        )

        ids = existing.get("ids", [])

        if ids:
            self.store.delete(
                ids=ids,
            )

    def get_file_sha(
        self,
        file_path: str,
        repository: str,
        branch: str,
    ) -> str | None:
        result = self.store.get(
            where={
                "$and": [
                    {
                        "file_path": file_path,
                    },
                    {
                        "repository": repository,
                    },
                    {
                        "branch": branch,
                    },
                ]
            },
            limit=1,
        )

        metadatas = result.get(
            "metadatas",
            [],
        )

        if not metadatas:
            return None

        return metadatas[0].get(
            "file_sha"
        )

    def search(
        self,
        query: str,
        k: int = 5,
    ) -> list[Document]:
        return self.store.similarity_search(
            query,
            k=k,
        )