from datetime import datetime
from pathlib import Path


class AppLogger:
    def __init__(self, log_file: Path) -> None:
        self.log_file = log_file

    def log(self, text: str) -> None:
        print(text)
        with self.log_file.open("a", encoding="utf-8") as log_file:
            log_file.write(text + "\n")

    def register_execution_start(self) -> None:
        now = datetime.now().strftime("%d/%m/%Y às %H:%M:%S")
        self.log("\n" + "=" * 50)
        self.log(f"🕒 EXECUÇÃO DO AGENTE: {now}")
        self.log("=" * 50 + "\n")
