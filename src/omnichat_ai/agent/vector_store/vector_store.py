from langchain_core.vectorstores import VectorStoreRetriever
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from omnichat_ai.agent.vector_store import embeddings
import os

QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
client = QdrantClient(url=QDRANT_URL)

quadrant_vector_store = QdrantVectorStore(
    client=client,
    collection_name="omni_chat",
    embedding=embeddings.embeddings,
)