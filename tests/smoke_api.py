"""End-to-end smoke test: запускает реальный сервер и гоняет API через requests.

Запуск: python tests/smoke_api.py
"""
import asyncio
import json
import os
import sys
import tempfile
import threading

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from board import Board
from server import start_server

TOKEN = "testtok"


def main():
    with tempfile.TemporaryDirectory() as downloads:
        check_api(downloads)


def check_api(downloads):
    ready = {"event": threading.Event()}
    # сервер — в отдельном потоке со своим asyncio-циклом
    stop_event_box = {}

    def thread_main():
        async def amain():
            board = Board()
            board.add_text("привет с ПК", source="pc")
            runner, port = await start_server(board, TOKEN, downloads, host="127.0.0.1")
            ready["port"] = port
            ready["board"] = board
            stop_event_box["stop"] = asyncio.Event()
            stop_event_box["loop"] = asyncio.get_running_loop()
            ready["event"].set()
            await stop_event_box["stop"].wait()
            await runner.cleanup()

        asyncio.run(amain())

    t = threading.Thread(target=thread_main, daemon=True)
    t.start()
    assert ready["event"].wait(5), "server did not start"
    base = f"http://127.0.0.1:{ready['port']}"

    # 1. без токена — 403
    assert requests.get(f"{base}/api/items").status_code == 403
    assert requests.get(f"{base}/b/wrong").status_code == 403

    # 2. страница отдаётся, токен подставлен
    r = requests.get(f"{base}/b/{TOKEN}")
    assert r.status_code == 200 and TOKEN in r.text and "<title>Drop</title>" in r.text

    # 3. items видит затравочный текст
    items = requests.get(f"{base}/api/items", params={"t": TOKEN}).json()
    assert len(items) == 1 and items[0]["text"] == "привет с ПК"

    # 4. send добавляет текст "с телефона"
    r = requests.post(f"{base}/api/send", params={"t": TOKEN},
                      json={"text": "код 482910"})
    assert r.status_code == 200 and r.json()["source"] == "phone"

    # 5. upload кириллического файла
    r = requests.post(f"{base}/api/upload", params={"t": TOKEN},
                      files={"file": ("отчёт ы.txt", "содержимое файла".encode())})
    assert r.status_code == 200, r.text
    up = r.json()
    saved = os.path.join(downloads, "отчёт ы.txt")
    assert os.path.isfile(saved), os.listdir(downloads)

    # 6. скачивание: контент и RFC5987-имя
    r = requests.get(f"{base}/dl/{up['id']}", params={"t": TOKEN})
    assert r.content.decode() == "содержимое файла"
    assert "filename*=UTF-8''" in r.headers["Content-Disposition"]

    # 7. пустой текст — 400
    assert requests.post(f"{base}/api/send", params={"t": TOKEN},
                         json={"text": "  "}).status_code == 400

    # 8. SSE: событие добавления приходит
    sse = requests.get(f"{base}/api/events", params={"t": TOKEN},
                       stream=True, timeout=10)
    requests.post(f"{base}/api/send", params={"t": TOKEN}, json={"text": "live!"})
    got = None
    for line in sse.iter_lines(decode_unicode=True):
        if line.startswith("data: "):
            got = json.loads(line[6:])
            break
    assert got and got["op"] == "add" and got["item"]["text"] == "live!"
    sse.close()

    stop_event_box["loop"].call_soon_threadsafe(stop_event_box["stop"].set)
    t.join(5)
    print("SMOKE OK: all 8 checks passed, port", ready["port"])


if __name__ == "__main__":
    main()
