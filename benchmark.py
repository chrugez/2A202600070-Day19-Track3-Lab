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
    "Who founded OpenAI?",
    "When was OpenAI founded?",
    "How is Microsoft connected to OpenAI?",
    "Which products are connected to OpenAI?",
    "Who founded Microsoft?",
    "When was Microsoft founded?",
    "Who founded Google?",
    "What company does Google own?",
    "How is DeepMind connected to Google?",
    "Who founded DeepMind?",
    "What did DeepMind create?",
    "Who founded Meta?",
    "What product does Meta develop?",
    "Who founded Anthropic?",
    "What product does Anthropic develop?",
    "How is AWS connected to Amazon?",
    "What services does AWS provide?",
    "Who founded NVIDIA?",
    "Why is NVIDIA relevant to artificial intelligence?",
    "Who founded Apple?"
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

    cost_text = f"""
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

    with open("outputs/cost_analysis.txt", "w", encoding="utf-8") as f:
        f.write(cost_text)

    print("\nSaved benchmark to outputs/benchmark_results.csv")
    print("Saved cost analysis to outputs/cost_analysis.txt")


if __name__ == "__main__":
    main()