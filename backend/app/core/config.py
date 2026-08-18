from pydantic_settings import BaseSettings, SettingsConfigDict

# The stand-in used for local development. Anything deployed must override it
# from the secret manager — see the validator below.
DEV_JWT_SECRET = "dev-only-insecure-secret-do-not-use-in-any-deployment"
MIN_JWT_SECRET_LENGTH = 32


class Settings(BaseSettings):
    """All configuration comes from the environment (RULES.md C7).

    In a deployed environment these are injected from the cloud's secret
    manager; locally they come from .env (which is gitignored).
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    api_v1_prefix: str = "/api/v1"

    # "local" for development; anything else is treated as deployed and is
    # held to the checks in `_reject_insecure_deployment`.
    environment: str = "local"

    database_url: str = "postgresql+psycopg://ticketing:localdev@localhost:5432/ticketing"

    # Overridden from the secret manager in every deployed environment.
    jwt_secret: str = DEV_JWT_SECRET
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

    # Directory holding the built frontend. Set in the combined image; empty
    # in local development, where Vite serves the frontend separately.
    static_dir: str = ""

    @property
    def is_local(self) -> bool:
        return self.environment.strip().lower() == "local"

    def check_deployable(self) -> None:
        """Refuse to start a deployed instance with development defaults.

        A silent fallback to the known development signing key would let
        anyone mint valid tokens for any user, including an admin — and it
        would fail open, looking perfectly healthy. Better to refuse to boot:
        a container that will not start is obvious, a forged admin token is
        not.

        Deliberately *not* a pydantic validator: a ValidationError echoes the
        whole input dict into the traceback, which would put DATABASE_URL —
        password and all — into the container logs on every failed boot
        (RULES.md S3).
        """
        if self.is_local:
            return

        problems = []
        if self.jwt_secret == DEV_JWT_SECRET:
            problems.append(
                "JWT_SECRET is still the development default. Generate one and "
                "inject it from the secret manager:\n"
                '    python -c "import secrets; print(secrets.token_urlsafe(32))"'
            )
        elif len(self.jwt_secret) < MIN_JWT_SECRET_LENGTH:
            problems.append(
                f"JWT_SECRET is shorter than {MIN_JWT_SECRET_LENGTH} characters."
            )

        if self.storage_backend == "local":
            problems.append(
                "STORAGE_BACKEND is 'local' — attachments would be written to "
                "the container filesystem and lost on restart. Use s3, azure "
                "or gcs."
            )
        elif not self.storage_bucket:
            problems.append(
                f"STORAGE_BACKEND is '{self.storage_backend}' but "
                "STORAGE_BUCKET is empty."
            )

        if problems:
            # Only what is wrong, never the offending values (RULES.md S3).
            raise RuntimeError(
                f"Refusing to start with ENVIRONMENT={self.environment!r}:\n  - "
                + "\n  - ".join(problems)
            )


settings = Settings()
settings.check_deployable()
