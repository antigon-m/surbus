from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    PROJECT_NAME: str = "Surbus"
    API_V1_PREFIX: str = "/api/v1"


settings = Settings()
