from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration comes from the environment (RULES.md C7).

    In a deployed environment these are injected from the cloud's secret
    manager; locally they come from .env (which is gitignored).
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    api_v1_prefix: str = "/api/v1"

    database_url: str = "postgresql+psycopg://ticketing:localdev@localhost:5432/ticketing"

    # Overridden from the secret manager in every deployed environment.
    jwt_secret: str = "dev-only-insecure-secret-do-not-use-in-any-deployment"
    jwt_algorithm: str = "HS256"
    jwt_ttl_minutes: int = 12 * 60

    # "local" for development; "s3" | "azure" | "gcs" when deployed.
    storage_backend: str = "local"
    storage_bucket: str = ""
    storage_local_path: str = ".local_storage"
    # Azure only: the storage account name.
    azure_account_name: str = ""

    # Attachment limits, enforced server-side (RULES.md C8).
    max_upload_bytes: int = 5 * 1024 * 1024
    allowed_content_types: list[str] = [
        "image/png",
        "image/jpeg",
        "image/gif",
        "image/webp",
        "application/pdf",
        "text/plain",
    ]

    cors_origins: list[str] = ["http://localhost:5173"]


settings = Settings()
