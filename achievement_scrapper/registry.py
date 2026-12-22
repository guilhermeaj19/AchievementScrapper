import json
from pathlib import Path
from typing import Any

from achievement_scrapper.app_logger import AppLogger


class RegistryStore:
    def __init__(self, registry_file: Path, logger: AppLogger) -> None:
        self.registry_file = registry_file
        self.logger = logger

    def load(self) -> dict[str, Any]:
        if self.registry_file.exists():
            try:
                with self.registry_file.open("r", encoding="utf-8") as registry:
                    return json.load(registry)
            except Exception as exc:
                self.logger.log(f"❌ Erro carregando banco local: {exc}")
        return {}

    def save(self, data: dict[str, Any]) -> None:
        with self.registry_file.open("w", encoding="utf-8") as registry:
            json.dump(data, registry, indent=4, ensure_ascii=False)
