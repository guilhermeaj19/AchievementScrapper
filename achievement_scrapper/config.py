from dataclasses import dataclass
from pathlib import Path
import json


REQUEST_HEADERS = {
    "Accept": "application/json",
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
}


@dataclass(frozen=True)
class ScraperConfig:
    username: str | None = None
    registry_file: Path = Path("xbox_completed_registry.json")
    config_file: Path = Path("config.json")
    webhook_url: str | None = None
    openxbl_api_key: str | None = None
    xbox_user_id: str | None = None

    log_file: Path = Path("a.log")
    debug_html_file: Path = Path("debug.html")
    page_size: int = 50
    discord_message_limit: int = 2000

    def __post_init__(self):
        self.load_config()

    def load_config(self):
        if self.config_file.exists():
            try:
                with self.config_file.open("r", encoding="utf-8") as f:
                    config_data = json.load(f)
                    for key, value in config_data.items():
                        if hasattr(self, key):
                            object.__setattr__(self, key, value)
            except (json.JSONDecodeError, OSError) as exc:
                print(f"❌ Falha ao carregar {self.config_file}: {exc}")

    @staticmethod
    def request_headers() -> dict[str, str]:
        return dict(REQUEST_HEADERS)