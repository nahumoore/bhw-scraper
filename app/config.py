from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Browser / fetch behaviour
    headless: bool = True
    solve_cloudflare: bool = True
    fetch_timeout: int = 60  # seconds; passed as network_idle timeout

    # Security guard — only allow scraping this host
    allowed_host: str = "blackhatworld.com"

    class Config:
        env_prefix = "BHW_"  # BHW_HEADLESS=false etc.


settings = Settings()
