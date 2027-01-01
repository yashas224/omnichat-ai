
import logging

from langchain_core.documents import Document
from langchain_docling import DoclingLoader
import tiktoken
from omnichat_ai.agent.vector_store import vector_store
from docling.chunking import HybridChunker
from docling_core.transforms.chunker.tokenizer.openai import OpenAITokenizer
from omnichat_ai.agent.vector_store.embeddings import embedding_model
logger = logging.getLogger(__name__)

#  chunking
chunker = HybridChunker(
    tokenizer=OpenAITokenizer(
        tokenizer=tiktoken.encoding_for_model(embedding_model),
        max_tokens=512,
    )
)

def ingest_pdf_document(path: str, user_id  : str,file_id:  str, file_name: str):
    try:
        #  document loader
        loader = DoclingLoader(file_path=path,chunker=chunker)
        documents: list[Document] = loader.load()

        for doc in documents:
            doc.metadata.update({
                "user_id":user_id,
                "file_id": file_id,
                "file_name": file_name,
            })
        #  to prevemt dulicate entry 
        vector_store.delete_file_chunks(file_id)

        # vectore DB ingestion  
        vector_store.quadrant_vector_store.add_documents(documents=documents)
    except Exception as ex:
        logger.exception("Ingestion failed for %s", file_id)
        vector_store.delete_file_chunks(file_id)
        raise ex



