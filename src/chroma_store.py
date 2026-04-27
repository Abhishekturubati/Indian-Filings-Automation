from chromadb import PersistentClient
from dotenv import load_dotenv
from llm import openrouter_ef

load_dotenv()

client = PersistentClient(path="./chroma_db")

indian_collection = client.get_or_create_collection(
    name="indian_financial_docs",
    # CHANGE: Use openrouter_ef
    embedding_function=openrouter_ef,
    metadata={
        "hnsw:space": "cosine",
        "hnsw:M": 64,
        "hnsw:construction_ef": 400,
        "hnsw:search_ef": 200
    }
)