"""
Асинхронный клиент Telegraph API (telegra.ph).

Использует aiohttp (уже в зависимостях проекта). Токен берётся из окружения
TELEGRAPH_ACCESS_TOKEN и никогда не логируется.
"""

import asyncio
import json
import os
import re
from typing import Any, Callable, Dict, List, Optional, cast

import aiohttp

from .constants import TELEGRAPH_API_BASE

FLOOD_WAIT_RE = re.compile(r"FLOOD_WAIT_(\d+)")
# Пауза между запросами при публикации, чтобы не ловить FLOOD_WAIT.
PUBLISH_DELAY_SECONDS = 0.5


class TelegraphError(Exception):
    """Ошибка обращения к Telegraph API."""


class TelegraphClient:
    """Тонкая обёртка над createPage / editPage / getPage."""

    def __init__(self, access_token: Optional[str] = None, api_base: str = TELEGRAPH_API_BASE):
        self.access_token = access_token if access_token is not None else os.getenv("TELEGRAPH_ACCESS_TOKEN")
        self.api_base = api_base.rstrip("/")

    async def _post(self, method: str, data: Dict[str, Any], max_retries: int = 8) -> Dict[str, Any]:
        if not self.access_token and method != "getPage":
            raise TelegraphError("TELEGRAPH_ACCESS_TOKEN is not configured")

        url = f"{self.api_base}/{method}"
        timeout = aiohttp.ClientTimeout(total=60)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for attempt in range(max_retries + 1):
                async with session.post(url, data=data) as response:
                    body = await response.text()
                    if response.status != 200:
                        raise TelegraphError(f"{method} HTTP {response.status}: {body[:300]}")
                    try:
                        payload = json.loads(body)
                    except json.JSONDecodeError as exc:
                        raise TelegraphError(f"{method} invalid JSON: {body[:300]}") from exc

                if payload.get("ok"):
                    return cast(Dict[str, Any], payload["result"])

                error = str(payload.get("error") or "")
                match = FLOOD_WAIT_RE.search(error)
                if match and attempt < max_retries:
                    # Telegraph просит подождать N секунд перед повтором.
                    await asyncio.sleep(int(match.group(1)) + 1)
                    continue
                raise TelegraphError(f"{method} error: {error}")

        raise TelegraphError(f"{method} error: max retries exceeded")

    async def create_page(self, title: str, author_name: str, content: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Создаёт страницу и возвращает result (path, url, ...)."""
        return await self._post(
            "createPage",
            {
                "access_token": self.access_token,
                "title": title,
                "author_name": author_name,
                "content": json.dumps(content, ensure_ascii=False),
                "return_content": "false",
            },
        )

    async def edit_page(self, path: str, title: str, author_name: str, content: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Редактирует страницу (полностью заменяет контент)."""
        return await self._post(
            "editPage",
            {
                "access_token": self.access_token,
                "path": path,
                "title": title,
                "author_name": author_name,
                "content": json.dumps(content, ensure_ascii=False),
                "return_content": "false",
            },
        )

    async def get_page(self, path: str) -> Optional[Dict[str, Any]]:
        """Возвращает result (views, url, ...) или None, если страница недоступна."""
        try:
            return await self._post("getPage", {"path": path, "return_content": "false"})
        except TelegraphError:
            return None

    async def publish(
        self,
        title: str,
        author_name: str,
        pages: List[List[Dict[str, Any]]],
        footer_builder: Callable[[Optional[str], Optional[str]], Dict[str, Any]],
        link_rewriter: Optional[Callable[[List[Dict[str, Any]], List[Dict[str, Any]]], List[Dict[str, Any]]]] = None,
    ) -> List[Dict[str, Any]]:
        """Создаёт все страницы, затем дописывает футер и переписывает ссылки.

        Args:
            title: Заголовок книги (для первой страницы).
            author_name: Имя автора.
            pages: Список страниц, каждая — список Telegraph-нод.
            footer_builder: Функция (prev_url, next_url) -> node футера.
            link_rewriter: Функция (content, created) -> content, вызывается
                после создания всех страниц (для переписывания ссылок на
                абсолютные URL, напр. сносок).

        Returns:
            Список dict с ключами path и url для каждой страницы.
        """
        total = len(pages)
        created: List[Dict[str, Any]] = []
        for index, content in enumerate(pages):
            page_title = title if index == 0 else f"{title} (cont. {index + 1})"
            result = await self.create_page(page_title, author_name, content)
            created.append({"path": result["path"], "url": result["url"]})
            if index < total - 1:
                await asyncio.sleep(PUBLISH_DELAY_SECONDS)

        for index, page in enumerate(created):
            prev_url = created[index - 1]["url"] if index > 0 else None
            next_url = created[index + 1]["url"] if index < total - 1 else None
            footer = footer_builder(prev_url, next_url)
            page_title = title if index == 0 else f"{title} (cont. {index + 1})"
            content = list(pages[index])
            if link_rewriter is not None:
                content = link_rewriter(content, created)
            content = content + [footer]
            await self.edit_page(page["path"], page_title, author_name, content)
            if index < total - 1:
                await asyncio.sleep(PUBLISH_DELAY_SECONDS)

        return created


def get_telegraph_client() -> TelegraphClient:
    """Возвращает клиент, читающий токен из окружения при каждом вызове."""
    return TelegraphClient()
