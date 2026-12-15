from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    LANGCHAIN_API_KEY: str = ""
    # Off by default: when "true", every user conversation is sent to LangSmith.
    LANGCHAIN_TRACING_V2: str= "false"
    LANGSMITH_PROJECT :str = "Roofly Chatbot"
    LANGCHAIN_ENDPOINT :str = "https://api.smith.langchain.com"
    EMBEDDING_MODEL :str = "text-embedding-3-large"
    LOG_LEVEL: str = 'INFO'
    MODEL_NAME: str = 'gpt-4o'
    MODEL_NAME_MIN: str = 'gpt-4o-mini'
    DOCUMENTS_JSON_PATH: str = "test_data.json"
    SOURCE_DATA: str = r"services/source_doc"
    FAISS_INDEX_PATH: str = SOURCE_DATA + "_faiss_index"
    MIN_CHUNK_SIZE: int = 300
    BREAKPOINT_THRESHOLD: float = 0.5


settings = Settings()
