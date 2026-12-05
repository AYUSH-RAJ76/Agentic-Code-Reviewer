from langchain_huggingface import HuggingFaceEmbeddings


class CodeEmbeddingService:
    def __init__(self) -> None:
        self.embeddings = HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2",
            model_kwargs={
                "device": "cpu",
            },
            encode_kwargs={
                "normalize_embeddings": True,
            },
        )

    def embed_text(self, text: str) -> list[float]:
        return self.embeddings.embed_query(text)

    def embed_documents(
        self,
        documents: list[str],
    ) -> list[list[float]]:
        return self.embeddings.embed_documents(documents)