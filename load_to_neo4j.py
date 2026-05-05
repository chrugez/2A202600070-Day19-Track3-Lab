import os
import re
import pandas as pd
from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv()

NEO4J_URI = os.getenv("NEO4J_URI")
NEO4J_USERNAME = os.getenv("NEO4J_USERNAME")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")


def sanitize_relation_type(relation: str) -> str:
    relation = relation.upper().strip()
    relation = re.sub(r"[^A-Z0-9_]", "_", relation)
    relation = re.sub(r"_+", "_", relation)
    relation = relation.strip("_")

    if not relation:
        relation = "RELATED_TO"

    if relation[0].isdigit():
        relation = "REL_" + relation

    return relation


def create_constraints(tx):
    tx.run("""
    CREATE CONSTRAINT entity_name_unique IF NOT EXISTS
    FOR (e:Entity)
    REQUIRE e.name IS UNIQUE
    """)


def clear_database(tx):
    tx.run("MATCH (n) DETACH DELETE n")


def insert_triple(tx, subject: str, relation: str, obj: str, source_doc_id: int):
    relation_type = sanitize_relation_type(relation)

    query = f"""
    MERGE (s:Entity {{name: $subject}})
    MERGE (o:Entity {{name: $object}})
    MERGE (s)-[r:{relation_type}]->(o)
    SET r.source_doc_id = $source_doc_id,
        r.relation = $relation
    """

    tx.run(
        query,
        subject=subject,
        object=obj,
        relation=relation,
        source_doc_id=int(source_doc_id)
    )


def main():
    triples_path = "outputs/triples.csv"

    if not os.path.exists(triples_path):
        raise FileNotFoundError("outputs/triples.csv not found. Run extract_triples.py first.")

    df = pd.read_csv(triples_path)

    driver = GraphDatabase.driver(
        NEO4J_URI,
        auth=(NEO4J_USERNAME, NEO4J_PASSWORD)
    )

    with driver.session() as session:
        print("Creating constraints...")
        session.execute_write(create_constraints)

        print("Clearing old database...")
        session.execute_write(clear_database)

        print("Loading triples into Neo4j...")
        for _, row in df.iterrows():
            session.execute_write(
                insert_triple,
                row["subject"],
                row["relation"],
                row["object"],
                row["source_doc_id"]
            )

    driver.close()

    print("Loaded triples into Neo4j successfully.")
    print(f"Total triples loaded: {len(df)}")


if __name__ == "__main__":
    main()