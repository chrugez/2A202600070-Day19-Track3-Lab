import os
import json
import re
import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def read_corpus(path: str) -> list[str]:
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()

    documents = [doc.strip() for doc in text.split("\n\n") if doc.strip()]
    return documents


def clean_json_text(text: str) -> str:
    text = text.strip()

    if text.startswith("```json"):
        text = text.replace("```json", "", 1).strip()

    if text.startswith("```"):
        text = text.replace("```", "", 1).strip()

    if text.endswith("```"):
        text = text[:-3].strip()

    return text


def extract_triples(document: str) -> list[dict]:
    prompt = f"""
You are an information extraction system.

Extract knowledge graph triples from the text below.

Return ONLY valid JSON in this exact format:
[
  {{"subject": "...", "relation": "...", "object": "..."}}
]

Rules:
- Use concise entity names.
- Use UPPERCASE_SNAKE_CASE relation names.
- Extract company, founder, product, ownership, investment, creation, competition, technology, and year relationships.
- Do not invent facts.
- Do not include explanations.
- Treat years as objects when they are important, for example ("OpenAI", "FOUNDED_IN", "2015").

Text:
{document}
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": "You extract structured knowledge graph triples from text."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0
    )

    raw = response.choices[0].message.content
    raw = clean_json_text(raw)

    try:
        triples = json.loads(raw)
    except json.JSONDecodeError:
        print("Invalid JSON returned by model:")
        print(raw)
        return []

    valid_triples = []

    for triple in triples:
        if not isinstance(triple, dict):
            continue

        if {"subject", "relation", "object"}.issubset(triple.keys()):
            valid_triples.append({
                "subject": str(triple["subject"]).strip(),
                "relation": str(triple["relation"]).strip(),
                "object": str(triple["object"]).strip()
            })

    return valid_triples


def normalize_entity(entity: str) -> str:
    entity = entity.strip()

    replacements = {
        "Open AI": "OpenAI",
        "OpenAI Inc.": "OpenAI",
        "Google LLC": "Google",
        "Microsoft Corporation": "Microsoft",
        "Meta Platforms": "Meta",
        "Amazon Web Services": "AWS",
        "XAI": "xAI",
        "Twitter/X": "X"
    }

    return replacements.get(entity, entity)


def normalize_relation(relation: str) -> str:
    relation = relation.upper().strip()
    relation = re.sub(r"[^A-Z0-9_]", "_", relation)
    relation = re.sub(r"_+", "_", relation)
    relation = relation.strip("_")

    if not relation:
        return "RELATED_TO"

    if relation[0].isdigit():
        relation = "REL_" + relation

    return relation


def main():
    os.makedirs("outputs", exist_ok=True)

    documents = read_corpus("data/tech_company_corpus.txt")
    all_triples = []

    for i, doc in enumerate(documents, start=1):
        print(f"Extracting triples from document {i}/{len(documents)}...")
        triples = extract_triples(doc)

        for triple in triples:
            subject = normalize_entity(triple["subject"])
            relation = normalize_relation(triple["relation"])
            obj = normalize_entity(triple["object"])

            if subject and relation and obj:
                all_triples.append({
                    "subject": subject,
                    "relation": relation,
                    "object": obj,
                    "source_doc_id": i
                })

    df = pd.DataFrame(all_triples)

    if df.empty:
        print("No triples extracted.")
        return

    df = df.drop_duplicates(subset=["subject", "relation", "object"])
    df.to_csv("outputs/triples.csv", index=False)

    print("\nSaved triples to outputs/triples.csv")
    print(df.head(30))
    print(f"\nTotal triples: {len(df)}")


if __name__ == "__main__":
    main()