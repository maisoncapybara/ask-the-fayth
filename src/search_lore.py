import json
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from openai import OpenAI

# Load environment variables from project root .env
base_dir = Path(__file__).resolve().parent.parent
load_dotenv(base_dir / ".env")

client = OpenAI()

EMBEDDING_MODEL = "text-embedding-3-small"
ANSWER_MODEL = "gpt-4.1-mini"
TOP_K = 5


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def load_embeddings(path: Path) -> list[dict]:
    records = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            records.append(json.loads(line))
    return records


def embed_query(query: str) -> np.ndarray:
    response = client.embeddings.create(
        model=EMBEDDING_MODEL,
        input=query,
    )
    return np.array(response.data[0].embedding)


def search(query: str, records: list[dict], top_k: int = TOP_K) -> list[tuple[float, dict]]:
    query_vec = embed_query(query)
    scores = []

    for record in records:
        emb = np.array(record["embedding"])
        score = cosine_similarity(query_vec, emb)
        scores.append((score, record))

    scores.sort(reverse=True, key=lambda x: x[0])
    return scores[:top_k]


def format_context(results: list[tuple[float, dict]]) -> str:
    context_blocks = []

    for idx, (score, record) in enumerate(results, start=1):
        block = (
            f"Source {idx}\n"
            f"Title: {record['title']}\n"
            f"Category: {record['category']}\n"
            f"Section: {record['section_with_context']}\n"
            f"Similarity: {score:.3f}\n"
            f"Source URL: {record['source_url']}\n"
            f"Text:\n{record['text']}"
        )
        context_blocks.append(block)

    return "\n\n".join(context_blocks)


def generate_answer(query: str, results: list[tuple[float, dict]]) -> str:
    context = format_context(results)

    system_prompt = (
        "You are a helpful Final Fantasy X lore assistant. "
        "Answer using only the retrieved context. "
        "If the answer is not supported by the context, say that the retrieved lore does not fully answer the question. "
        "Prefer concise, clear answers and mention uncertainty when appropriate."
    )

    user_prompt = (
        f"Question:\n{query}\n\n"
        f"Retrieved lore context:\n{context}\n\n"
        "Write a grounded answer based only on the retrieved lore. "
        # "After the answer, include a short section called 'Sources used' with bullet points listing the title and section for the most relevant sources."
    )

    response = client.responses.create(
        model=ANSWER_MODEL,
        input=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )

    return response.output_text.strip()


def print_sources(results: list[tuple[float, dict]]) -> None:
    print("\nRetrieved chunks:\n")
    for score, record in results:
        print(f"- {record['title']} — {record['section_with_context']} (score={score:.3f})")


def main() -> None:
    embeddings_path = base_dir / "data" / "embeddings" / "lore_embeddings.jsonl"
    records = load_embeddings(embeddings_path)

    while True:
        query = input("\nAsk the Fayth: ").strip()

        if not query:
            continue
        if query.lower() in {"quit", "exit"}:
            break

        results = search(query, records)
        answer = generate_answer(query, results)

        print("\nAnswer:\n")
        print(answer)
        # print_sources(results)


if __name__ == "__main__":
    main()