# Cost and Time Analysis

## 1. Benchmark Summary

| Metric | Value |
|---|---:|
| Number of benchmark questions | 20 |
| Total Flat RAG query time | 23.1393 seconds |
| Total GraphRAG query time | 24.0294 seconds |
| Average Flat RAG query time | 1.1570 seconds |
| Average GraphRAG query time | 1.2015 seconds |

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

Number of benchmark questions: 20

Total Flat RAG query time: 23.1393 seconds
Total GraphRAG query time: 24.0294 seconds

Average Flat RAG query time: 1.1570 seconds
Average GraphRAG query time: 1.2015 seconds

Analysis:
GraphRAG has higher indexing cost because it requires entity extraction and relation extraction before loading the graph into Neo4j.
Flat RAG is easier to build because it only needs text retrieval.
However, GraphRAG is usually more reliable for multi-hop questions because it retrieves explicit relationships between entities.
Flat RAG may retrieve incomplete or loosely related text chunks, which can lead to missing information or hallucination.
