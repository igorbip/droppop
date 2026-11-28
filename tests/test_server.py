"""Local desktop and phone API tests."""
import asyncio

from aiohttp.test_utils import TestClient, TestServer

from board import Board
from server import make_app

TOKEN = "phone-token"
DESK = "desk-token"


def run(coro_fn):
    async def wrapper(tmp="."):
        state = {"desk": DESK, "lan_url": "http://192.168.24.2:8765/b/" + TOKEN}
        board = Board()
        app = make_app(board, TOKEN, tmp, state)
        client = TestClient(TestServer(app))
        await client.start_server()
        try:
            await coro_fn(client, board, state)
        finally:
            await client.close()

    return wrapper


def test_desk_endpoints_reject_phone_token(tmp_path):
    @run
    async def inner(client, board, state):
        for path in ("/api/state", "/api/qr.svg"):
            r = await client.get(path + ("&" if "?" in path else "?") + "t=" + TOKEN)
            assert r.status == 403, path
        for path in ("/api/remove", "/api/add-files"):
            r = await client.post(path + "?t=" + TOKEN, json={"id": "x", "paths": []})
            assert r.status == 403, path
        r = await client.get(f"/desk/{TOKEN}")
        assert r.status == 403

    asyncio.run(inner(str(tmp_path)))


def test_desk_page_and_state_with_desk_token(tmp_path):
    @run
    async def inner(client, board, state):
        r = await client.get(f"/desk/{DESK}")
        assert r.status == 200
        html = await r.text()
        assert DESK in html and TOKEN not in html and "{{DESK}}" not in html

        r = await client.get("/api/state?d=" + DESK)
        body = await r.json()
        assert body["lan_url"] == state["lan_url"]

        r = await client.get(f"/api/qr.svg?d={DESK}")
        assert r.status == 200 and r.content_type == "image/svg+xml"
        assert (await r.text()).startswith("<svg")

    asyncio.run(inner(str(tmp_path)))


def test_source_depends_on_token(tmp_path):
    @run
    async def inner(client, board, state):
        assert (await client.post("/api/send?t=" + TOKEN, json={"text": "с телефона"})).status == 200
        assert (await client.post("/api/send?d=" + DESK, json={"text": "с ПК"})).status == 200
        assert [(i.source, i.text) for i in board.items] == [("pc", "с ПК"), ("phone", "с телефона")]

    asyncio.run(inner(str(tmp_path)))


def test_add_files_keeps_original_path(tmp_path):
    src = tmp_path / "отчёт.pdf"
    src.write_bytes(b"x" * 10)

    @run
    async def inner(client, board, state):
        r = await client.post("/api/add-files?d=" + DESK,
                              json={"paths": [str(src), str(tmp_path / "нет.txt")]})
        assert (await r.json())["added"][0]["name"] == "отчёт.pdf"
        assert len(board.items) == 1
        assert board.items[0].path == str(src)  # оригинал, а не копия в Downloads
        assert board.items[0].source == "pc"

    asyncio.run(inner(str(tmp_path)))


def test_phone_still_works_without_desk_state(tmp_path):
    """Старый путь (TUI, state не передан) не должен сломаться."""

    async def inner():
        board = Board()
        app = make_app(board, TOKEN, str(tmp_path))
        client = TestClient(TestServer(app))
        await client.start_server()
        try:
            assert (await client.get("/api/items?t=" + TOKEN)).status == 200
            assert (await client.get("/api/state?d=")).status == 403
            assert (await client.get("/desk/x")).status == 403
        finally:
            await client.close()

    asyncio.run(inner())


def test_zip_bundles_selected_files(tmp_path):
    import io
    import zipfile

    a = tmp_path / "a.jpg"; a.write_bytes(b"AAA")
    b = tmp_path / "sub"; b.mkdir(); b = b / "a.jpg"; b.write_bytes(b"BBBB")
    c = tmp_path / "c.mov"; c.write_bytes(b"C")

    @run
    async def inner(client, board, state):
        ia = board.add_file(str(a), source="pc")
        ib = board.add_file(str(b), source="pc")
        board.add_file(str(c), source="pc")  # не выбран — в архив не попадает
        r = await client.get(f"/api/zip?t={TOKEN}&ids={ia.id},{ib.id},nope")
        assert r.status == 200
        zf = zipfile.ZipFile(io.BytesIO(await r.read()))
        # одинаковые имена не затирают друг друга
        assert sorted(zf.namelist()) == ["a (1).jpg", "a.jpg"]
        assert {zf.read(n) for n in zf.namelist()} == {b"AAA", b"BBBB"}

        assert (await client.get(f"/api/zip?ids={ia.id}")).status == 403
        assert (await client.get(f"/api/zip?t={TOKEN}&ids=nope")).status == 404

    asyncio.run(inner(str(tmp_path)))


def test_download_preserves_media_type(tmp_path):
    f = tmp_path / "IMG_1.HEIC"; f.write_bytes(b"x")

    @run
    async def inner(client, board, state):
        it = board.add_file(str(f), source="pc")
        r = await client.get(f"/dl/{it.id}?t={TOKEN}")
        assert r.headers["Content-Type"].startswith("image/heic")

    asyncio.run(inner(str(tmp_path)))



def test_phone_uploads_with_the_same_name_keep_both_files(tmp_path):
    from aiohttp import FormData

    @run
    async def inner(client, board, state):
        async def upload(data):
            form = FormData()
            form.add_field("file", data, filename="notes.txt")
            response = await client.post("/api/upload?t=" + TOKEN, data=form)
            assert response.status == 200
            return (await response.json())["name"]

        names = await asyncio.gather(upload(b"first"), upload(b"second"))
        assert set(names) == {"notes.txt", "notes (1).txt"}
        assert {path.read_bytes() for path in tmp_path.iterdir()} == {b"first", b"second"}

    asyncio.run(inner(str(tmp_path)))


def test_oversized_upload_leaves_no_partial_file(tmp_path, monkeypatch):
    from aiohttp import FormData
    import server

    monkeypatch.setattr(server, "MAX_UPLOAD", 64)

    @run
    async def inner(client, board, state):
        form = FormData()
        form.add_field("file", b"x" * 128, filename="large.txt")
        response = await client.post("/api/upload?t=" + TOKEN, data=form)
        assert response.status == 413
        assert not board.items
        assert not list(tmp_path.iterdir())

    asyncio.run(inner(str(tmp_path)))


def test_disconnected_upload_leaves_no_partial_file(tmp_path):
    from server import start_server

    async def wait_for(check):
        async with asyncio.timeout(3):
            while not check():
                await asyncio.sleep(0.02)

    async def inner():
        board = Board()
        runner, port = await start_server(board, TOKEN, str(tmp_path), ports=range(0, 1))
        try:
            _, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.write(
                f"POST /api/upload?t={TOKEN} HTTP/1.1\r\nHost: 127.0.0.1\r\n"
                "Content-Type: multipart/form-data; boundary=drop-test\r\n"
                "Content-Length: 1000000\r\n\r\n"
                "--drop-test\r\nContent-Disposition: form-data; name=\"file\"; "
                "filename=\"partial.txt\"\r\n\r\n".encode() + b"x" * 300_000
            )
            try:
                await writer.drain()
                await wait_for(lambda: list(tmp_path.glob("*.part")))
            finally:
                writer.close()
                await writer.wait_closed()
            await wait_for(lambda: not list(tmp_path.iterdir()))
            assert not board.items
        finally:
            await runner.cleanup()

    asyncio.run(inner())


def test_image_preview_serves_a_shared_photo_inline(tmp_path):
    import base64

    photo = tmp_path / "фото.PNG"
    content = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jR9sAAAAASUVORK5CYII="
    )
    photo.write_bytes(content)

    @run
    async def inner(client, board, state):
        item = board.add_file(str(photo), source="pc")
        assert item.to_dict()["preview"] is True
        assert (await client.get(f"/image/{item.id}")).status == 403

        response = await client.get(f"/image/{item.id}?t={TOKEN}")
        assert response.status == 200 and response.content_type == "image/png"
        assert response.headers["Content-Disposition"].startswith("inline;")
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert await response.read() == content

        download = await client.get(f"/dl/{item.id}?t={TOKEN}")
        assert download.headers["Content-Disposition"].startswith("attachment;")
        assert await download.read() == content

    asyncio.run(inner(str(tmp_path)))


def test_non_raster_files_are_download_only(tmp_path):
    vector = tmp_path / "vector.svg"
    vector.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")

    @run
    async def inner(client, board, state):
        item = board.add_file(str(vector), source="pc")
        assert item.to_dict()["preview"] is False
        assert (await client.get(f"/image/{item.id}?t={TOKEN}")).status == 404
        response = await client.get(f"/dl/{item.id}?t={TOKEN}")
        assert response.status == 200
        assert response.headers["Content-Disposition"].startswith("attachment;")

    asyncio.run(inner(str(tmp_path)))


def test_event_stream_sends_a_frame_as_soon_as_it_opens():
    @run
    async def inner(client, board, state):
        async with client.get(f"/api/events?t={TOKEN}") as response:
            assert response.status == 200
            line = await asyncio.wait_for(response.content.readline(), timeout=1)
            assert line == b": connected\n"

    asyncio.run(inner())


def test_closing_server_ends_an_open_event_stream(tmp_path):
    from aiohttp import ClientSession
    from server import start_server

    async def inner():
        board = Board()
        runner, port = await start_server(board, TOKEN, str(tmp_path), ports=range(0, 1))
        try:
            async with ClientSession() as session:
                async with session.get(f"http://127.0.0.1:{port}/api/events?t={TOKEN}") as response:
                    assert await response.content.readline() == b": connected\n"
                    await asyncio.wait_for(runner.cleanup(), timeout=1)
                    assert await response.content.read() == b"\n"
        finally:
            await runner.cleanup()

    asyncio.run(inner())
