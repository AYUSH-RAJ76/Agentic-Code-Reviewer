from langchain_core.documents import Document

from app.rag.vector_store import CodeVectorStore


class RepositoryRetriever:
    def __init__(
        self,
        vector_store: CodeVectorStore | None = None,
    ) -> None:

        self.vector_store = (
            vector_store
            if vector_store is not None
            else CodeVectorStore()
        )

    def retrieve(
        self,
        query: str,
        k: int = 5,
    ) -> list[Document]:

        return self.vector_store.search(
            query=query,
            k=k,
        )