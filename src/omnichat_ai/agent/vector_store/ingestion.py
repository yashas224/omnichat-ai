from xml.dom.minidom import Document

from langchain_docling import DoclingLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from omnichat_ai.agent.vector_store import vector_store

def ingest_pdf_document(path:str):
    #  document loader
    loader = DoclingLoader(file_path=path)
    documents: list[Document] = loader.load()

    #  chunking
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=300, chunk_overlap=100)
    documents = text_splitter.split_documents(documents)

    # vectore DB ingestion
    vector_store.quadrant_vector_store.aadd_documents(documents=documents)


