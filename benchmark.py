import os
import time
import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI

from graphrag_query import answer_with_graphrag
from flat_rag import FlatRAG, read_documents

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


BENCHMARK_QUESTIONS = [
    "How is Microsoft connected to OpenAI?",
    "How is DeepMind connected to Google?",
    "How is AlphaGo connected to DeepMind and Lee Sedol?",
    "How is Elon Musk connected to both OpenAI and Tesla?",
    "How is Grok connected to xAI and X?",
    "How is GPT-4 connected to OpenAI?",
    "How is ChatGPT connected to OpenAI?",
    "How is Claude connected to Anthropic?",
    "How is Llama connected to Meta?",
    "How is AWS connected to Amazon and cloud infrastructure?",
    "How are GPUs connected to NVIDIA and artificial intelligence training?",
    "How is TikTok connected to ByteDance?",
    "How is Firefly connected to Adobe and generative AI?",
    "How is Watson connected to IBM?",
    "How is Einstein AI connected to Salesforce?",
    "How is Siri connected to Apple?",
    "How is Tesla connected to autonomous driving technologies and electric vehicles?",
    "How is Samsung connected to Apple in the smartphone market?",
    "How is Terraform connected to HashiCorp and infrastructure automation?",
    "How is Next.js connected to Vercel?"
]


def judge_answers(question: str, flat_answer: str, graph_answer: str) -> str:
    prompt = f"""
You are evaluating two RAG systems.

Question:
{question}

Flat RAG answer:
{flat_answer}

GraphRAG answer:
{graph_answer}

Decide which answer is better.

Return only one of these labels:
Flat RAG
GraphRAG
Tie

Criteria:
- factual correctness
- completeness
- directness
- no hallucination
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": "You are a strict evaluator of RAG answers."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0
    )

    label = response.choices[0].message.content.strip()

    if label not in {"Flat RAG", "GraphRAG", "Tie"}:
        return "Manual Review"

    return label


def main():
    os.makedirs("outputs", exist_ok=True)

    documents = read_documents("data/tech_company_corpus.txt")
    flat_rag = FlatRAG(documents)

    rows = []

    total_flat_time = 0.0
    total_graph_time = 0.0

    for i, question in enumerate(BENCHMARK_QUESTIONS, start=1):
        print(f"Running benchmark {i}/{len(BENCHMARK_QUESTIONS)}: {question}")

        start = time.time()
        flat_result = flat_rag.answer(question)
        flat_time = time.time() - start
        total_flat_time += flat_time

        start = time.time()
        graph_result = answer_with_graphrag(question)
        graph_time = time.time() - start
        total_graph_time += graph_time

        better = judge_answers(
            question,
            flat_result["answer"],
            graph_result["answer"]
        )

        rows.append({
            "question": question,
            "flat_rag_answer": flat_result["answer"],
            "graphrag_answer": graph_result["answer"],
            "matched_graph_entity": graph_result["entity"],
            "flat_rag_time_seconds": round(flat_time, 4),
            "graphrag_time_seconds": round(graph_time, 4),
            "better_system": better,
            "notes": ""
        })

    df = pd.DataFrame(rows)
    df.to_csv("outputs/benchmark_results.csv", index=False)

    flat_avg = total_flat_time / len(BENCHMARK_QUESTIONS)
    graph_avg = total_graph_time / len(BENCHMARK_QUESTIONS)

    cost_text = f"""# Cost and Time Analysis

## 1. Benchmark Summary

| Metric | Value |
|---|---:|
| Number of benchmark questions | {len(BENCHMARK_QUESTIONS)} |
| Total Flat RAG query time | {total_flat_time:.4f} seconds |
| Total GraphRAG query time | {total_graph_time:.4f} seconds |
| Average Flat RAG query time | {flat_avg:.4f} seconds |
| Average GraphRAG query time | {graph_avg:.4f} seconds |

## 2. Indexing Cost

GraphRAG has a higher indexing cost than Flat RAG because it requires an additional entity and relation extraction step before data can be loaded into Neo4j.

The indexing pipeline includes:

1. Reading the raw text corpus.
2. Calling an LLM to extract triples.
3. Normalizing entities and relations.
4. Saving triples to `outputs/triples.csv`.
5. Loading triples into Neo4j.

Flat RAG has a lower indexing cost because it only builds a text retrieval structure from the original corpus.

## 3. Query-Time Cost

Flat RAG retrieves text chunks using TF-IDF similarity, then sends the retrieved context to the LLM.

GraphRAG first retrieves structured 2-hop graph context from Neo4j, then sends the graph context to the LLM.

In this project, GraphRAG may take slightly longer per query because it needs to connect to Neo4j and run a Cypher query. However, the retrieved context is usually more structured and relationship-focused.

## 4. Accuracy and Hallucination Analysis

Flat RAG works well for simple questions where the answer appears directly in one retrieved document.

However, Flat RAG may perform worse when:

- The question requires multi-hop reasoning.
- The answer depends on explicit relationships between multiple entities.
- The retrieved text chunks are incomplete or only loosely related to the question.

GraphRAG is stronger for questions such as:

- `How is Microsoft connected to OpenAI?`
- `How is Google connected to DeepMind?`
- `What product does Anthropic develop?`

Because GraphRAG retrieves explicit relationships like:

```text
Microsoft --INVESTED_IN--> OpenAI
Google --OWNS--> DeepMind
Anthropic --DEVELOPS--> Claude
Cost and time analysis

Number of benchmark questions: {len(BENCHMARK_QUESTIONS)}

Total Flat RAG query time: {total_flat_time:.4f} seconds
Total GraphRAG query time: {total_graph_time:.4f} seconds

Average Flat RAG query time: {flat_avg:.4f} seconds
Average GraphRAG query time: {graph_avg:.4f} seconds

Analysis:
GraphRAG has higher indexing cost because it requires entity extraction and relation extraction before loading the graph into Neo4j.
Flat RAG is easier to build because it only needs text retrieval.
However, GraphRAG is usually more reliable for multi-hop questions because it retrieves explicit relationships between entities.
Flat RAG may retrieve incomplete or loosely related text chunks, which can lead to missing information or hallucination.
"""

    with open("outputs/cost_analysis.md", "w", encoding="utf-8") as f:
        f.write(cost_text)

    print("\nSaved benchmark to outputs/benchmark_results.csv")
    print("Saved cost analysis to outputs/cost_analysis.md")


if __name__ == "__main__":
    main()
