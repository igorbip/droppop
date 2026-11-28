"""Headless smoke test for the optional terminal interface."""
import asyncio
import os
import sys

import aiohttp

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from drop import DropApp
from textual.widgets import Input, ListView


async def main():
    app = DropApp()
    async with app.run_test() as pilot:
        await pilot.pause()
        assert app.port
        base = f"http://127.0.0.1:{app.port}"

        # ПК -> доска: вводим текст в Input
        inp = app.query_one("#inp", Input)
        inp.value = "от пк привет"
        await pilot.press("enter")
        await pilot.pause()
        assert app.board.items[0].text == "от пк привет"

        # телефон -> ПК: POST в API, проверяем доску и ленту
        async with aiohttp.ClientSession() as s:
            r = await s.post(f"{base}/api/send", params={"t": app.token},
                             json={"text": "код 482910"})
            assert r.status == 200
        await pilot.pause(0.2)
        assert app.board.items[0].text == "код 482910"
        assert app.board.items[0].source == "phone"
        feed = app.query_one("#feed", ListView)
        assert len(feed.children) == 2

        # удаление: фокус на ленту, выделяем первый, жмём d
        feed.focus()
        await pilot.press("down", "d")
        await pilot.pause()
        assert len(app.board.items) == 1

    print("TUI SMOKE OK")


asyncio.run(main())
