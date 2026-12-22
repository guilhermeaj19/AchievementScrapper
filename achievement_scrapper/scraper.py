from typing import Any

import requests

from achievement_scrapper.app_logger import AppLogger
from achievement_scrapper.config import ScraperConfig
from achievement_scrapper.discord_notifier import DiscordNotifier
from achievement_scrapper.open_xbl import OpenXBLClient, process_game
from achievement_scrapper.registry import RegistryStore


class AchievementScraper:
    def __init__(
        self,
        client: OpenXBLClient,
        registry: RegistryStore,
        notifier: DiscordNotifier,
        logger: AppLogger,
    ) -> None:
        self.client = client
        self.registry = registry
        self.notifier = notifier
        self.logger = logger

    def analyze_profile(self) -> None:
        try:
            html = self.client.fetch_profile()
            games = self.client.fetch_all_games(html)
        except Exception as exc:
            self.logger.log(f"❌ Falha ao acessar OpenXBL: {exc}")
            return

        self.logger.log(f"📊 Total de jogos coletados: {len(games)}")
        if not games:
            self.logger.log(
                "⚠️ Nenhum jogo encontrado.\n"
                "Possíveis causas:\n"
                "- Perfil privado ou sem jogos visíveis\n"
                "- Erro ou bloqueio na API do OpenXBL"
            )
            return

        previous_registry = self.registry.load()
        new_registry: dict[str, Any] = {}
        parse_errors = 0

        for game in games:
            try:
                result = process_game(game)
                if not result:
                    continue
                game_id = result["game_id"]
                new_registry[game_id] = {
                    "titulo": result["titulo"],
                    "gs_atual": result["gs_atual"],
                    "gs_total": result["gs_total"],
                }
            except Exception as exc:
                parse_errors += 1
                self.logger.log(f"⚠️ Erro parseando jogo: {exc}")

        self.logger.log(f"✅ Jogos Xbox processados: {len(new_registry)}")
        if parse_errors:
            self.logger.log(f"⚠️ Erros de parsing: {parse_errors}")

        if not previous_registry:
            self.registry.save(new_registry)
            self.logger.log(
                f"📦 Primeira execução.\n{len(new_registry)} jogos registrados."
            )
            return

        old_count = len(previous_registry)
        new_count = len(new_registry)
        if old_count > 20:
            safe_limit = int(old_count * 0.70)
            if new_count < safe_limit:
                self.logger.log(
                    "🚨 Coleta aparentemente incompleta.\n"
                    f"Antigo: {old_count}\n"
                    f"Novo: {new_count}\n"
                    "Snapshot NÃO será sobrescrito."
                )
                return

        alerts_completed = []
        alerts_incomplete = []
        for game_id, new_data in new_registry.items():
            if game_id not in previous_registry:
                continue

            old_data = previous_registry[game_id]
            old_total = int(old_data.get("gs_total", 0))
            new_total = int(new_data.get("gs_total", 0))
            old_gs = int(old_data.get("gs_atual", 0))
            title = new_data["titulo"]

            if new_total > old_total:
                difference = new_total - old_total
                if old_total > 0 and old_gs == old_total:
                    alerts_completed.append(
                        f"🚨 **{title}**\n"
                        f"`+{difference}G` de gamerscore  •  "
                        f"`{old_total}G ➜ {new_total}G`\n"
                    )
                else:
                    alerts_incomplete.append(
                        f"🚨 **{title}** ({old_gs}G/{old_total}G)\n"
                        f"`+{difference}G` de gamerscore  •  "
                        f"`{old_total}G ➜ {new_total}G`\n"
                    )

        self.registry.save(new_registry)
        self.logger.log("\n" + "#" * 50)
        self.logger.log("RESULTADO DA VARREDURA")
        self.logger.log("#" * 50 + "\n")

        if alerts_completed:
            self.logger.log(f"🔔 {len(alerts_completed)} alteração(ões):\n")
            for alert in alerts_completed:
                self.logger.log(alert)
            self.notifier.send_alerts(alerts_completed, completed=True)
        else:
            self.logger.log(
                "✅ Nenhum dos seus jogos "
                "100% concluídos recebeu "
                "novas conquistas."
            )

        if alerts_incomplete:
            self.logger.log(f"🔔 {len(alerts_incomplete)} alteração(ões):\n")
            for alert in alerts_incomplete:
                self.logger.log(alert)
            self.notifier.send_alerts(alerts_incomplete, completed=False)
        else:
            self.logger.log(
                "✅ Nenhum dos seus jogos "
                "não concluídos recebeu "
                "novas conquistas."
            )


def create_scraper(config: ScraperConfig) -> AchievementScraper:
    logger = AppLogger(config.log_file)
    session = requests.Session()
    session.headers.update(config.request_headers())
    return AchievementScraper(
        client=OpenXBLClient(config, session, logger),
        registry=RegistryStore(config.registry_file, logger),
        notifier=DiscordNotifier(
            config.webhook_url,
            config.discord_message_limit,
            logger,
        ),
        logger=logger,
    )