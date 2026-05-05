# LAB DAY 19: Building GraphRAG with Tech Company Corpus

## 1. Objective

The objective of this lab is to build a GraphRAG system using a technology company corpus. The system extracts entities and relations from raw text, constructs a knowledge graph in Neo4j, performs multi-hop querying, and compares the result with a Flat RAG baseline.

## 2. Research Questions

### 2.1 Entity Extraction

Entity Extraction is the process of identifying important objects in text, such as companies, founders, products, technologies, and years. In this project, entities are represented as Neo4j nodes with the label `Entity`.

### 2.2 Relation Extraction

Relation Extraction identifies the semantic relationship between two entities. For example:

- OpenAI FOUNDED_BY Sam Altman
- Microsoft INVESTED_IN OpenAI
- Google OWNS DeepMind

In Neo4j, these relationships are represented as directed edges.

### 2.3 Deduplication

Deduplication is important because the same entity can appear in multiple forms, such as OpenAI, Open AI, or OpenAI Inc. Without deduplication, the graph may contain duplicate nodes, which reduces the quality of multi-hop traversal.

### 2.4 BFS / Graph Traversal vs Vector Search

Graph traversal follows explicit relationships between nodes. For example, from Microsoft to OpenAI, and then from OpenAI to ChatGPT or Sam Altman.

Vector search retrieves text chunks based on semantic similarity. It is useful for finding relevant text, but it may miss explicit multi-hop relationships.

## 3. System Design

The system contains two pipelines:

### 3.1 GraphRAG Pipeline

Corpus → LLM Triple Extraction → Neo4j Knowledge Graph → 2-hop Cypher Retrieval → LLM Answer

### 3.2 Flat RAG Pipeline

Corpus → TF-IDF Retrieval → Retrieved Text → LLM Answer

## 4. Implementation

The implementation uses:

- Python
- Neo4j
- Neo4j Python Driver
- OpenAI API
- pandas
- scikit-learn

## 5. Neo4j Graph Schema

Each entity is represented as:

```cypher
(:Entity {name: "OpenAI"})