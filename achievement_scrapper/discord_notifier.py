from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import requests

from achievement_scrapper.app_logger import AppLogger


class DiscordNotifier:
    def __init__(
        self,
        webhook_url: str,
        message_limit: int,
        logger: AppLogger,
    ) -> None:
        self.webhook_url = webhook_url
        self.message_limit = message_limit
        self.logger = logger

    def send_alerts(self, alerts: list[str], completed: bool = False) -> None:
        if not alerts:
            return

        parsed_url = urlsplit(self.webhook_url)
        if (
            parsed_url.scheme != "https"
            or parsed_url.hostname not in {"discord.com", "discordapp.com"}
            or not parsed_url.path.startswith("/api/webhooks/")
        ):
            self.logger.log(
                f"❌ {self.webhook_url} não contém uma URL válida de webhook Discord."
            )
            return

        messages = []
        message = ""
        for alert in alerts:
            parts = [
                alert[index:index + self.message_limit - 1]
                for index in range(0, len(alert), self.message_limit - 1)
            ]

            for part in parts:
                separator = "\n" if message else ""
                if len(message) + len(separator) + len(part) > (
                    self.message_limit - 100
                ):
                    messages.append(message)
                    message = ""
                    separator = ""
                message += separator + part

        if message:
            messages.append(message)

        for index, message_block in enumerate(messages):
            embed_payload = {
                "title": "🎮 Conquistas: Jogos Completos 🏆✅" if completed else "🎮 Conquistas: Jogos Incompletos 🏆❌",
                "description": message_block,
                "color": 15158332,
                "timestamp": datetime.now(timezone.utc)
                .isoformat()
                .replace("+00:00", "Z"),
                "footer": {"text": f"Parte {index + 1}/{len(messages)}"},
            }

            try:
                response = requests.post(
                    self.webhook_url,
                    json={"embeds": [embed_payload]},
                    timeout=15,
                )
            except requests.RequestException as exc:
                self.logger.log(
                    f"❌ Falha ao enviar alerta ao Discord ({type(exc).__name__})."
                )
                return

            if not response.ok:
                self.logger.log(
                    f"❌ Discord rejeitou o embed (HTTP {response.status_code})."
                )
                return

        self.logger.log("✅ Alertas visuais enviados ao Discord com sucesso.")
