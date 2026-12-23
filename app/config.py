from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # "ollama" (local, default) or "openai"
    llm_provider: str = "ollama"
    openai_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434/v1"
    chat_model: str = "llama3.2:3b"
    embed_model: str = "nomic-embed-text"
    # Some embedding models expect a task prefix. For nomic-embed-text these are
    # "search_document: " and "search_query: ". Changing them requires a new /ingest.
    # No clear gain in our evaluation, so they are off by default.
    embed_document_prefix: str = ""
    embed_query_prefix: str = ""

    qdrant_url: str = "http://localhost:6333"
    collection: str = "factory_docs"

    chunk_size: int = 800
    chunk_overlap: int = 150
    extract_tables: bool = True  # add table rows with column names (pdfplumber)
    top_k: int = 5
    use_bm25: bool = True
    use_reranker: bool = False
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    # Optional tracing, see app/tracing.py
    langfuse_enabled: bool = False
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_base_url: str = "https://cloud.langfuse.com"

    data_dir: str = "data/docs"
    chunks_path: str = "data/chunks.jsonl"


settings = Settings()
