import json
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

base_dir = Path(__file__).resolve().parent.parent
load_dotenv(base_dir / ".env")

print("Loaded key:", os.getenv("OPENAI_API_KEY") is not None)

client = OpenAI()


def load_chunks(path: Path) -> list[dict]:
    chunks = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            chunks.append(json.loads(line))
    return chunks


def make_embedding_text(chunk: dict) -> str:
    return (
        f"Title: {chunk['title']}\n"
        f"Category: {chunk['category']}\n"
        f"Section: {chunk['section_with_context']}\n\n"
        f"{chunk['text']}"
    )


def main() -> None:
    base_dir = Path(__file__).resolve().parent.parent
    input_path = base_dir / "data" / "chunks" / "lore_chunks.jsonl"
    output_dir = base_dir / "data" / "embeddings"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "lore_embeddings.jsonl"

    chunks = load_chunks(input_path)

    with open(output_path, "w", encoding="utf-8") as f:
        for i, chunk in enumerate(chunks, start=1):
            embedding_input = make_embedding_text(chunk)

            response = client.embeddings.create(
                model="text-embedding-3-small",
                input=embedding_input,
            )

            record = {
                "chunk_id": chunk["chunk_id"],
                "doc_id": chunk["doc_id"],
                "title": chunk["title"],
                "category": chunk["category"],
                "section": chunk["section"],
                "section_with_context": chunk["section_with_context"],
                "source_url": chunk["source_url"],
                "text": chunk["text"],
                "embedding": response.data[0].embedding,
            }

            f.write(json.dumps(record) + "\n")
            print(f"Embedded {i}/{len(chunks)}: {chunk['chunk_id']}")

    print(f"\nSaved embeddings to {output_path}")


if __name__ == "__main__":
    main()