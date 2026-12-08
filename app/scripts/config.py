# # Env settings (DB, NVIDIA API, LLM, Embedding)
# # app/config.py
# from pydantic_settings import BaseSettings, SettingsConfigDict

# from dotenv import load_dotenv

# # 1. Load the base .env file
# load_dotenv()



# class Settings(BaseSettings):
#     database_url: str = ""
#     gemini_api_key: str = ""
#     gemini_model: str = "gemini-3.5-flash-lite"
#     gemini_embedding_model: str = "gemini-embedding-001"
#     embedding_dimensions: int = 768


#     model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    
#     @property
#     def normalized_db_url(self) -> str:
#         url = self.database_url.strip()
#         if url.startswith("postgres://"):
#             url = url.replace("postgres://", "postgresql://", 1)
#         return url

#     @property
#     def psycopg_url(self) -> str:
#         return self.database_url.replace("postgresql+psycopg://", "postgresql://", 1)


# settings = Settings()


from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()


class Settings(BaseSettings):

    database_url: str = ""
    gemini_api_key: str = ""

    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_embedding_model: str = "gemini-embedding-001"
    embedding_dimensions: int = 768

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )

    @property
    def psycopg_url(self) -> str:
        url = self.database_url.strip()

        if url.startswith("postgres://"):
            url = url.replace(
                "postgres://",
                "postgresql://",
                1
            )

        if url.startswith("postgresql+psycopg://"):
            url = url.replace(
                "postgresql+psycopg://",
                "postgresql://",
                1
            )

        return url


settings = Settings()
