import os
from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv()

NEO4J_URI = os.getenv("NEO4J_URI")
NEO4J_USERNAME = os.getenv("NEO4J_USERNAME")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")


def main():
    driver = GraphDatabase.driver(
        NEO4J_URI,
        auth=(NEO4J_USERNAME, NEO4J_PASSWORD)
    )

    with driver.session() as session:
        node_count = session.run("""
        MATCH (n)
        RETURN count(n) AS count
        """).single()["count"]

        rel_count = session.run("""
        MATCH ()-[r]->()
        RETURN count(r) AS count
        """).single()["count"]

        relation_types = session.run("""
        MATCH ()-[r]->()
        RETURN type(r) AS relation_type, count(r) AS count
        ORDER BY count DESC
        """)

        print("Graph statistics")
        print("----------------")
        print(f"Number of nodes: {node_count}")
        print(f"Number of relationships: {rel_count}")
        print("\nRelationship types:")

        for record in relation_types:
            print(f"- {record['relation_type']}: {record['count']}")

    driver.close()


if __name__ == "__main__":
    main()