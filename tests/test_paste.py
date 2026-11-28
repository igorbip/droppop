"""Вставка в TUI: многострочный текст и разорванные ссылки."""
import os
import sys

import pytest
from textual import events

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from drop import DropApp, DropInput

URL = "https://example.test/" + "long-path/" * 20


def _wrapped(sep: str) -> str:
    return URL[:70] + sep + "  " + URL[70:140] + sep + "  " + URL[140:]


@pytest.mark.parametrize("sep", ["\n", "\r\n", "\r"], ids=["lf", "crlf", "cr"])
def test_paste_wrapped_uri_lands_whole(sep):
    async def run():
        app = DropApp()
        async with app.run_test() as pilot:
            app.query_one(DropInput).post_message(events.Paste(_wrapped(sep)))
            await pilot.pause()
            leftover = app.query_one(DropInput).value
        assert len(app.board.items) == 1, "текст не отправлен на доску"
        assert app.board.items[0].text == URL
        assert leftover == "", "первая строка не должна протекать в поле ввода"

    import asyncio
    asyncio.run(run())


def test_paste_multiline_text_lands_whole():
    async def run():
        app = DropApp()
        async with app.run_test() as pilot:
            app.query_one(DropInput).post_message(
                events.Paste("первая строка\r  вторая строка"))
            await pilot.pause()
        assert len(app.board.items) == 1
        assert app.board.items[0].text == "первая строка\n  вторая строка"

    import asyncio
    asyncio.run(run())


def test_paste_single_line_goes_to_input():
    async def run():
        app = DropApp()
        async with app.run_test() as pilot:
            app.query_one(DropInput).post_message(events.Paste("просто текст"))
            await pilot.pause()
            value = app.query_one(DropInput).value
        assert app.board.items == []
        assert value == "просто текст"

    import asyncio
    asyncio.run(run())
