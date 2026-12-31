
import logging

from langchain_core.documents import Document
from langchain_docling import DoclingLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from omnichat_ai.agent.vector_store import vector_store

logger = logging.getLogger(__name__)

def ingest_pdf_document(path: str, user_id  : str,file_id:  str, file_name: str):
    try:
        #  document loader
        loader = DoclingLoader(file_path=path)
        documents: list[Document] = loader.load()


        #  chunking
        text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
        documents : list[Document]= text_splitter.split_documents(documents)

        for doc in documents:
            doc.metadata.update({
                "user_id":user_id,
                "file_id": file_id,
                "file_name": file_name,
            })

        # vectore DB ingestion
        vector_store.quadrant_vector_store.add_documents(documents=documents)
    except Exception as ex:
        logger.exception("Ingestion failed for %s", file_id)
        raise ex



