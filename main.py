import sys

from achievement_scrapper.app_logger import AppLogger
from achievement_scrapper.config import ScraperConfig
from achievement_scrapper.scraper import create_scraper


CONFIG = ScraperConfig()


def registrar_inicio_log() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    AppLogger(CONFIG.log_file).register_execution_start()


def analisar_perfil_exophase() -> None:
    create_scraper(CONFIG).analyze_profile()


def main() -> None:
    registrar_inicio_log()
    analisar_perfil_exophase()


if __name__ == "__main__":
    main()
