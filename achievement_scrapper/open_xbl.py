import json
import os
import time
from typing import Any

import requests

from achievement_scrapper.app_logger import AppLogger
from achievement_scrapper.config import ScraperConfig

OPENXBL_BASE_URL = "https://api.xbl.io"


class OpenXBLClient:
    def __init__(
        self,
        config: ScraperConfig,
        session: requests.Session,
        logger: AppLogger,
    ) -> None:
        self.config = config
        self.session = session
        self.logger = logger
        self.api_key = (
            getattr(config, "openxbl_api_key", None)
            or os.getenv("OPENXBL_API_KEY", "")
        ).strip()
        self._xuid: str | None = getattr(config, "xbox_user_id", None)

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise RuntimeError(
                "OPENXBL_API_KEY não configurada (config.openxbl_api_key ou env)."
            )
        return {
            "X-Authorization": self.api_key,
            "Accept": "application/json",
        }

    def _get_json(
        self, url: str, params: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        backoff = 2.0
        for attempt in range(4):
            response = self.session.get(
                url,
                headers=self._headers(),
                params=params,
                timeout=30,
            )
            if response.status_code == 429 and attempt < 3:
                retry_after = response.headers.get("Retry-After")
                wait = float(retry_after) if retry_after else backoff
                self.logger.log(f"⏳ OpenXBL 429; aguardando {wait:.1f}s...")
                time.sleep(wait)
                backoff *= 2
                continue

            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                raise ValueError("Resposta inesperada do OpenXBL (não é objeto JSON).")
            return data

        raise RuntimeError("Limite de requisições (429) do OpenXBL excedido.")

    def _resolve_xuid(self) -> str:
            if self._xuid:
                return self._xuid

            account = self._get_json(f"{OPENXBL_BASE_URL}/v2/account")
            content = account.get("content") if isinstance(account.get("content"), dict) else account
            profile_users = content.get("profileUsers") or []

            if isinstance(profile_users, list) and profile_users:
                xuid = profile_users[0].get("id")
                if xuid:
                    self._xuid = str(xuid).strip()
                    return self._xuid

            raise ValueError("XUID da conta não encontrado no OpenXBL.")

    def fetch_profile(self) -> str:
        xuid = self._resolve_xuid()
        self.logger.log(f"🔄 OpenXBL XUID resolvido: {xuid}")
        payload = {"xuid": xuid}

        debug_file = getattr(self.config, "debug_html_file", None)
        if debug_file is not None:
            debug_file.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

        return json.dumps(payload)

    def fetch_all_games(self, html: str) -> list[dict[str, Any]]:
        xuid = self._xuid
        if not xuid and html:
            try:
                xuid = str(json.loads(html).get("xuid") or "").strip() or None
            except json.JSONDecodeError:
                xuid = None
        if not xuid:
            xuid = self._resolve_xuid()

        url = (
            getattr(self.config, "openxbl_achievements_url", None)
            or f"{OPENXBL_BASE_URL}/v2/achievements/player/{xuid}"
        ).format(xuid=xuid)

        games: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        continuation_token: str | None = None
        page = 1

        while True:
            params: dict[str, Any] = {}
            if continuation_token:
                params["continuationToken"] = continuation_token

            data = self._get_json(url, params=params or None)
            payload = (
                data.get("content")
                if isinstance(data.get("content"), dict)
                else data
            )

            titles = payload.get("titles") or []
            if not isinstance(titles, list) or not titles:
                break

            for item in titles:
                if not isinstance(item, dict):
                    continue
                title_id = str(
                    item.get("titleId")
                    or item.get("title_id")
                    or item.get("id")
                    or ""
                ).strip()
                if title_id:
                    if title_id in seen_ids:
                        continue
                    seen_ids.add(title_id)
                games.append(item)

            self.logger.log(f"📥 OpenXBL lote {page}: {len(titles)} jogos recebidos.")

            paging = (
                payload.get("pagingInfo")
                or data.get("pagingInfo")
                or {}
            )
            continuation_token = (
                paging.get("continuationToken")
                or payload.get("continuationToken")
                or data.get("continuationToken")
            )

            if not continuation_token:
                break
            page += 1

        return games


def process_game(game: dict[str, Any]) -> dict[str, Any] | None:
    title = str(
        game.get("name")
        or game.get("titleName")
        or game.get("titulo")
        or "Jogo sem nome"
    ).strip()

    game_id = str(
        game.get("titleId")
        or game.get("title_id")
        or game.get("game_id")
        or title
    ).strip()

    achievement = (
        game.get("achievement")
        if isinstance(game.get("achievement"), dict)
        else {}
    )

    gs_atual = int(achievement.get("currentGamerscore") or 0)

    if gs_atual <= 0:
        return None

    gs_total = int(achievement.get("totalGamerscore") or 0)

    return {
        "game_id": game_id,
        "titulo": title,
        "gs_atual": gs_atual,
        "gs_total": gs_total,
    }