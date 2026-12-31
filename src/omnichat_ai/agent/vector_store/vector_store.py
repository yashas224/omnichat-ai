from langchain_core.vectorstores import VectorStoreRetriever
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from omnichat_ai.agent.vector_store import embeddings
from qdrant_client.models import Distance, VectorParams

import os

collection_name="omni_chat"
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
client = QdrantClient(url=QDRANT_URL)

if not client.collection_exists(collection_name):
    vector_size = len(embeddings.embeddings.embed_query("sample text"))
    client.create_collection(
        collection_name=collection_name,
        vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE)
    )
    print(f"Created COllection {collection_name} in QDRANT Vector Store ")


quadrant_vector_store = QdrantVectorStore(
    client=client,
    collection_name=collection_name,
    embedding=embeddings.embeddings,
)