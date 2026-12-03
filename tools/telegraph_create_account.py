#!/usr/bin/env python3
"""
Standalone-скрипт для создания аккаунта Telegraph (telegra.ph).

Не импортируется приложением. Создаёт аккаунт через createAccount и печатает
access_token, который нужно вставить в .env как TELEGRAPH_ACCESS_TOKEN.

Использование:
    python tools/telegraph_create_account.py [short_name] [author_name] [author_url]

Пример:
    python tools/telegraph_create_account.py flibustabot Holy
"""

import asyncio
import json
import os
import sys

import aiohttp

# Standalone: не импортируем app, чтобы скрипт работал из любого каталога.
TELEGRAPH_API_BASE = os.getenv("TELEGRAPH_API_BASE", "https://api.telegra.ph")


async def create_account(short_name: str, author_name: str, author_url: str) -> None:
    url = f"{TELEGRAPH_API_BASE}/createAccount"
    payload = {
        "short_name": short_name,
        "author_name": author_name,
        "author_url": author_url,
    }
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(url, data=payload) as response:
            body = await response.text()
            if response.status != 200:
                print(f"HTTP {response.status}: {body}", file=sys.stderr)
                sys.exit(1)
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                print(f"Invalid JSON response: {body}", file=sys.stderr)
                sys.exit(1)

    if not data.get("ok"):
        print(f"Telegraph error: {data.get('error')}", file=sys.stderr)
        sys.exit(1)

    result = data["result"]
    print("Telegraph account created successfully.")
    print(f"  short_name : {result.get('short_name')}")
    print(f"  author_name: {result.get('author_name')}")
    print(f"  access_token: {result.get('access_token')}")
    print("\nAdd the following line to your .env file:")
    print(f"TELEGRAPH_ACCESS_TOKEN={result.get('access_token')}")


def main() -> None:
    short_name = sys.argv[1] if len(sys.argv) > 1 else "flibustarubot"
    author_name = sys.argv[2] if len(sys.argv) > 2 else "Holy Shithappens"
    author_url = sys.argv[3] if len(sys.argv) > 3 else "https://t.me/FlibustaRuBot"
    asyncio.run(create_account(short_name, author_name, author_url))


if __name__ == "__main__":
    main()
