import os
from dotenv import load_dotenv
from neo4j import GraphDatabase
from openai import OpenAI

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

NEO4J_URI = os.getenv("NEO4J_URI")
NEO4J_USERNAME = os.getenv("NEO4J_USERNAME")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")


def get_driver():
    return GraphDatabase.driver(
        NEO4J_URI,
        auth=(NEO4J_USERNAME, NEO4J_PASSWORD)
    )


def get_all_entities(tx):
    result = tx.run("""
    MATCH (e:Entity)
    RETURN e.name AS name
    ORDER BY name
    """)

    return [record["name"] for record in result]


def extract_query_entity_by_string_match(question: str, entities: list[str]) -> str | None:
    question_lower = question.lower()

    candidates = []

    for entity in entities:
        if entity.lower() in question_lower:
            candidates.append(entity)

    if not candidates:
        return None

    candidates.sort(key=len, reverse=True)
    return candidates[0]


def extract_query_entity_by_llm(question: str, entities: list[str]) -> str | None:
    entity_list = "\n".join(f"- {entity}" for entity in entities)

    prompt = f"""
You are an entity linker.

Given a user question and a list of graph entities, choose the single most relevant entity from the list.

Return only the entity name exactly as it appears in the list.
If no entity is relevant, return NONE.

Question:
{question}

Entities:
{entity_list}
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": "You link questions to graph entities."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0
    )

    entity = response.choices[0].message.content.strip()

    if entity == "NONE":
        return None

    if entity in entities:
        return entity

    return None


def get_2hop_graph_context(tx, entity: str) -> list[str]:
    result = tx.run("""
    MATCH path = (center:Entity {name: $entity})-[*1..2]-(neighbor)
    UNWIND relationships(path) AS rel
    WITH DISTINCT startNode(rel).name AS source,
                  type(rel) AS relation,
                  endNode(rel).name AS target
    RETURN source, relation, target
    ORDER BY source, relation, target
    """, entity=entity)

    lines = []

    for record in result:
        source = record["source"]
        relation = record["relation"]
        target = record["target"]

        lines.append(f"{source} --{relation}--> {target}")

    return lines


def answer_with_graphrag(question: str, use_llm_entity_linking: bool = False) -> dict:
    driver = get_driver()

    with driver.session() as session:
        entities = session.execute_read(get_all_entities)

        if use_llm_entity_linking:
            entity = extract_query_entity_by_llm(question, entities)
        else:
            entity = extract_query_entity_by_string_match(question, entities)

        if entity is None:
            driver.close()
            return {
                "entity": None,
                "context": "",
                "answer": "The graph does not contain a matching entity for this question."
            }

        context_lines = session.execute_read(get_2hop_graph_context, entity)

    driver.close()

    graph_context = "\n".join(context_lines)

    prompt = f"""
You are a GraphRAG question-answering assistant.

Answer the question using ONLY the graph context below.
If the answer is not present in the graph context, say that the graph does not contain enough information.

Question:
{question}

Graph context:
{graph_context}

Answer:
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": "You answer questions using graph context only."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0
    )

    answer = response.choices[0].message.content.strip()

    return {
        "entity": entity,
        "context": graph_context,
        "answer": answer
    }


if __name__ == "__main__":
    test_questions = [
        "How is Microsoft connected to OpenAI?",
        "Who founded DeepMind?",
        "What product does Anthropic develop?",
        "How is Google connected to DeepMind?"
    ]

    for question in test_questions:
        result = answer_with_graphrag(question)

        print("=" * 80)
        print("Question:", question)
        print("Matched entity:", result["entity"])
        print("\nGraph context:")
        print(result["context"])
        print("\nAnswer:")
        print(result["answer"])