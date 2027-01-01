from langchain_openai import OpenAIEmbeddings
embedding_model="text-embedding-3-large"
embeddings = OpenAIEmbeddings(
    model=embedding_model)