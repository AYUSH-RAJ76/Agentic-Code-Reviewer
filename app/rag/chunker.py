from dataclasses import dataclass

from langchain_text_splitters import (
    RecursiveCharacterTextSplitter,
)


@dataclass
class CodeChunk:
    file_path: str
    content: str
    chunk_index: int


class CodeChunker:
    def __init__(
        self,
        chunk_size: int = 1500,
        chunk_overlap: int = 200,
    ) -> None:

        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=[
                "\nclass ",
                "\ndef ",
                "\nasync def ",
                "\n\n",
                "\n",
                " ",
                "",
            ],
        )

    def chunk_file(
        self,
        file_path: str,
        content: str,
    ) -> list[CodeChunk]:

        chunks = self.splitter.split_text(content)

        return [
            CodeChunk(
                file_path=file_path,
                content=chunk,
                chunk_index=index,
            )
            for index, chunk in enumerate(chunks)
        ]