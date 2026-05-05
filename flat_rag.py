import os
from dotenv import load_dotenv
from openai import OpenAI
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def read_documents(path: str) -> list[str]:
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()

    documents = [doc.strip() for doc in text.split("\n\n") if doc.strip()]
    return documents


class FlatRAG:
    def __init__(self, documents: list[str]):
        self.documents = documents
        self.vectorizer = TfidfVectorizer()
        self.doc_vectors = self.vectorizer.fit_transform(documents)

    def retrieve(self, question: str, top_k: int = 2) -> str:
        question_vector = self.vectorizer.transform([question])
        similarities = cosine_similarity(question_vector, self.doc_vectors).flatten()

        top_indices = similarities.argsort()[-top_k:][::-1]
        retrieved_docs = [self.documents[i] for i in top_indices]

        return "\n\n".join(retrieved_docs)

    def answer(self, question: str, top_k: int = 2) -> dict:
        context = self.retrieve(question, top_k=top_k)

        prompt = f"""
You are a Flat RAG question-answering assistant.

Answer the question using ONLY the retrieved text context below.
If the answer is not present in the context, say that the context does not contain enough information.

Question:
{question}

Retrieved context:
{context}

Answer:
"""

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": "You answer questions using retrieved text context only."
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
            "context": context,
            "answer": answer
        }


if __name__ == "__main__":
    documents = read_documents("data/tech_company_corpus.txt")
    flat_rag = FlatRAG(documents)

    test_questions = [
        "How is Microsoft connected to OpenAI?",
        "Who founded DeepMind?",
        "What product does Anthropic develop?",
        "How is Google connected to DeepMind?"
    ]

    for question in test_questions:
        result = flat_rag.answer(question)

        print("=" * 80)
        print("Question:", question)
        print("\nRetrieved context:")
        print(result["context"])
        print("\nAnswer:")
        print(result["answer"])