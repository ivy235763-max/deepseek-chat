import os


class Settings:
    def __init__(self) -> None:
        self.database_url: str = os.getenv(
            "DATABASE_URL", "sqlite+aiosqlite:///./dev.sqlite3"
        )
        self.jwt_secret: str = os.getenv(
            "JWT_SECRET", "dev-only-insecure-secret-key-change-me-0123456789"
        )
        self.jwt_expire_minutes: int = int(os.getenv("JWT_EXPIRE_MINUTES", "10080"))
        self.deepseek_api_key: str = os.getenv("DEEPSEEK_API_KEY", "")
        self.deepseek_base_url: str = os.getenv(
            "DEEPSEEK_BASE_URL", "https://api.deepseek.com"
        )


settings = Settings()
