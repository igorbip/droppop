"""aiohttp server: phone-facing board page and API."""
from __future__ import annotations

import asyncio
import errno
import json
import mimetypes
import os
import re
import tempfile
import urllib.parse
import zipfile

from aiohttp import web
from aiohttp.web import AppKey

from board import Board, Item
from netutil import qr_svg

MAX_UPLOAD = 2 * 1024 ** 3  # 2 GB
HERE = os.path.dirname(os.path.abspath(__file__))

BOARD = AppKey("board", Board)
TOKEN = AppKey("token", str)
DOWNLOADS = AppKey("downloads", str)
STATE = AppKey("state", dict)
EVENT_STREAMS = AppKey("event_streams", set)

for extension, mime_type in (
    (".heic", "image/heic"), (".heif", "image/heif"), (".webp", "image/webp"),
    (".mov", "video/quicktime"), (".mp4", "video/mp4"), (".m4v", "video/x-m4v"),
):
    mimetypes.add_type(mime_type, extension)


async def response_headers(request: web.Request, response: web.StreamResponse) -> None:
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"


async def favicon(request: web.Request) -> web.Response:
    return web.Response(status=204)


async def asset(request: web.Request) -> web.FileResponse:
    return web.FileResponse(os.path.join(HERE, "ui.js"), headers={"Content-Type": "text/javascript"})


async def close_event_streams(app: web.Application) -> None:
    for stream in app[EVENT_STREAMS]:
        stream.cancel()


def make_app(board: Board, token: str, downloads_dir: str,
             state: dict | None = None) -> web.Application:
    app = web.Application(client_max_size=MAX_UPLOAD)
    app[BOARD] = board
    app[TOKEN] = token
    app[DOWNLOADS] = downloads_dir
    app[STATE] = state if state is not None else {"desk": None}
    app[EVENT_STREAMS] = set()

    app.router.add_get("/b/{token}", page)
    app.on_response_prepare.append(response_headers)
    app.on_shutdown.append(close_event_streams)
    app.router.add_get("/favicon.ico", favicon)
    app.router.add_get("/assets/ui.js", asset)
    app.router.add_get("/api/items", api_items)
    app.router.add_post("/api/send", api_send)
    app.router.add_post("/api/upload", api_upload)
    app.router.add_get("/api/events", api_events)
    app.router.add_get("/dl/{id}", download)
    app.router.add_get("/image/{id}", preview_image)
    app.router.add_get("/api/zip", download_zip)
    app.router.add_get("/desk/{desk}", desk_page)
    app.router.add_get("/api/state", api_state)
    app.router.add_get("/api/qr.svg", api_qr)
    app.router.add_post("/api/remove", api_remove)
    app.router.add_post("/api/add-files", api_add_files)
    return app


def _check(request: web.Request) -> None:
    if not _is_phone(request) and not _is_desk(request):
        raise web.HTTPForbidden(text="bad token")


def _is_phone(request: web.Request) -> bool:
    return request.query.get("t") == request.app[TOKEN]


def _is_loopback(request: web.Request) -> bool:
    transport = request.transport
    address = transport.get_extra_info("sockname") if transport else None
    return bool(address and address[0] == "127.0.0.1")


def _is_desk(request: web.Request) -> bool:
    desk = request.app[STATE].get("desk")
    return _is_loopback(request) and bool(desk) and request.query.get("d") == desk


def _need_desk(request: web.Request) -> None:
    if not _is_desk(request):
        raise web.HTTPForbidden(text="bad desk token")


def _source(request: web.Request) -> str:
    """Кто прислал: окно на ПК или телефон."""
    return "pc" if _is_desk(request) else "phone"


async def page(request: web.Request) -> web.Response:
    if request.match_info["token"] != request.app[TOKEN]:
        raise web.HTTPForbidden(text="bad token")
    with open(os.path.join(HERE, "page.html"), encoding="utf-8") as f:
        html = f.read().replace("{{TOKEN}}", request.app[TOKEN])
    return web.Response(text=html, content_type="text/html")


async def desk_page(request: web.Request) -> web.Response:
    desk = request.app[STATE].get("desk")
    if not _is_loopback(request) or not desk or request.match_info["desk"] != desk:
        raise web.HTTPForbidden(text="bad desk token")
    with open(os.path.join(HERE, "desk.html"), encoding="utf-8") as f:
        html = f.read().replace("{{DESK}}", desk)
    return web.Response(text=html, content_type="text/html")


async def api_state(request: web.Request) -> web.Response:
    _need_desk(request)
    return web.json_response({"lan_url": request.app[STATE].get("lan_url", "")})


async def api_qr(request: web.Request) -> web.Response:
    _need_desk(request)
    url = request.app[STATE].get("lan_url")
    if not url:
        raise web.HTTPNotFound()
    return web.Response(text=qr_svg(url), content_type="image/svg+xml")


async def api_remove(request: web.Request) -> web.Response:
    _need_desk(request)
    data = await request.json()
    ok = request.app[BOARD].remove(data.get("id", ""))
    return web.json_response({"ok": ok})


async def api_add_files(request: web.Request) -> web.Response:
    _need_desk(request)
    data = await request.json()
    paths = data.get("paths", []) if isinstance(data, dict) else []
    if not isinstance(paths, list) or any(not isinstance(path, str) for path in paths):
        raise web.HTTPBadRequest(text="invalid paths")

    results = []
    for path in paths:
        name = os.path.basename(path)
        if os.path.isabs(path) and os.path.isfile(path):
            try:
                item = request.app[BOARD].add_file(path, source="pc")
            except OSError:
                pass
            else:
                results.append({"name": name, "item": item.to_dict()})
                continue
        results.append({"name": name, "item": None})
    return web.json_response({"added": [r["item"] for r in results if r["item"]], "results": results})


async def api_items(request: web.Request) -> web.Response:
    _check(request)
    board: Board = request.app[BOARD]
    return web.json_response([i.to_dict() for i in board.items])


async def api_send(request: web.Request) -> web.Response:
    _check(request)
    data = await request.json()
    text = data.get("text") if isinstance(data, dict) else None
    if not isinstance(text, str) or not text.strip():
        raise web.HTTPBadRequest(text="empty text")
    item = request.app[BOARD].add_text(text, source=_source(request))
    return web.json_response(item.to_dict())


_RESERVED_NAMES = re.compile(r"(?i)(?:CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[1-9¹²³])")


def _safe_name(name: str) -> str:
    name = os.path.basename(name.replace("\\", "/"))
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(". ") or "file"
    if _RESERVED_NAMES.fullmatch(name.partition(".")[0].rstrip()):
        name = "_" + name
    # Leave room for the suffix when another file has this name.
    stem, extension = os.path.splitext(name)
    return (stem[:100] + extension[:20]).rstrip(". ")


def _save_upload(temporary: str, directory: str, name: str) -> str:
    stem, extension = os.path.splitext(name)
    destination = os.path.join(directory, name)
    suffix = 1
    while True:
        try:
            with open(destination, "xb"):
                pass
        except FileExistsError:
            destination = os.path.join(directory, f"{stem} ({suffix}){extension}")
            suffix += 1
        else:
            break
    try:
        os.replace(temporary, destination)
    except OSError:
        os.remove(destination)
        raise
    return destination


async def api_upload(request: web.Request) -> web.Response:
    _check(request)
    if request.content_type != "multipart/form-data":
        raise web.HTTPBadRequest(text="expected multipart upload")
    reader = await request.multipart()
    field = await reader.next()
    if field is None or field.name != "file":
        raise web.HTTPBadRequest(text="no file field")
    source = _source(request)
    directory = request.app[STATE].get("outgoing") if source == "pc" else request.app[DOWNLOADS]
    if not directory:
        raise web.HTTPBadRequest(text="no upload directory")

    temporary = None
    try:
        os.makedirs(directory, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=directory, suffix=".part", delete=False) as file:
            temporary = file.name
            total = 0
            while chunk := await field.read_chunk(256 * 1024):
                total += len(chunk)
                if total > MAX_UPLOAD:
                    raise web.HTTPRequestEntityTooLarge(max_size=MAX_UPLOAD, actual_size=total)
                file.write(chunk)
        path = _save_upload(temporary, directory, _safe_name(field.filename or "file"))
    except OSError as exc:
        if exc.errno == errno.ENOSPC:
            raise web.HTTPInsufficientStorage() from exc
        raise
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)

    item = request.app[BOARD].add_file(path, source=source)
    return web.json_response(item.to_dict())


async def api_events(request: web.Request) -> web.StreamResponse:
    _check(request)
    board: Board = request.app[BOARD]
    resp = web.StreamResponse(headers={
        "Content-Type": "text/event-stream",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
    })
    q = board.subscribe()
    streams = request.app[EVENT_STREAMS]
    stream = asyncio.current_task()
    streams.add(stream)
    try:
        await resp.prepare(request)
        await resp.write(b": connected\n\n")
        while True:
            try:
                event = await asyncio.wait_for(q.get(), timeout=25)
                payload = f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
            except asyncio.TimeoutError:
                payload = ": ping\n\n"  # keep-alive, чтобы прокси/телефон не рвали соединение
            await resp.write(payload.encode("utf-8"))
    except (ConnectionResetError, asyncio.CancelledError):
        pass
    finally:
        streams.discard(stream)
        board.unsubscribe(q)
    return resp


def _shared_file(request: web.Request) -> Item:
    _check(request)
    item = request.app[BOARD].get(request.match_info["id"])
    if item is None or item.kind != "file" or not os.path.isfile(item.path):
        raise web.HTTPNotFound(text="no such file")
    return item


async def download(request: web.Request) -> web.StreamResponse:
    item = _shared_file(request)
    quoted = urllib.parse.quote(item.name)
    return web.FileResponse(item.path, headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quoted}",
    })


async def preview_image(request: web.Request) -> web.StreamResponse:
    item = _shared_file(request)
    mime_type = item.preview_type()
    if mime_type is None:
        raise web.HTTPNotFound(text="no image preview")
    quoted = urllib.parse.quote(item.name)
    return web.FileResponse(item.path, headers={
        "Content-Type": mime_type,
        "Content-Disposition": f"inline; filename*=UTF-8''{quoted}",
        "Content-Security-Policy": "sandbox; default-src 'none'",
    })


class _ZipSink:
    """Non-seekable buffer for streaming ZIP output."""

    def __init__(self) -> None:
        self.buf = bytearray()

    def write(self, data) -> int:
        self.buf += data
        return len(data)

    def flush(self) -> None:
        pass

    def take(self) -> bytes:
        data, self.buf = bytes(self.buf), bytearray()
        return data


async def download_zip(request: web.Request) -> web.StreamResponse:

    _check(request)
    board: Board = request.app[BOARD]
    items = []
    for item_id in dict.fromkeys(request.query.get("ids", "").split(",")):
        item = board.get(item_id)
        if item and item.kind == "file" and os.path.isfile(item.path):
            items.append(item)
    if not items:
        raise web.HTTPNotFound(text="no files")
    resp = web.StreamResponse(headers={
        "Content-Type": "application/zip",
        "Content-Disposition": "attachment; filename=drop.zip",
    })
    await resp.prepare(request)
    sink = _ZipSink()
    used: set[str] = set()
    # медиа уже сжато — STORED, чтобы не жечь CPU; zip64 — файлы бывают > 4 ГБ
    with zipfile.ZipFile(sink, "w", zipfile.ZIP_STORED, allowZip64=True) as zf:
        for item in items:
            name, n = item.name, 1
            while name.casefold() in used:
                base, ext = os.path.splitext(item.name)
                name, n = f"{base} ({n}){ext}", n + 1
            used.add(name.casefold())
            with open(item.path, "rb") as src, zf.open(name, "w", force_zip64=True) as dst:
                while chunk := src.read(1024 * 256):
                    dst.write(chunk)
                    await resp.write(sink.take())
    await resp.write(sink.take())
    await resp.write_eof()
    return resp


async def start_server(
    board: Board,
    token: str,
    downloads_dir: str,
    host: str = "127.0.0.1",
    ports: range = range(8765, 8776),
    state: dict | None = None,
    *,
    lan_host: str | None = None,
) -> tuple[web.AppRunner, int]:
    app = make_app(board, token, downloads_dir, state)
    runner = web.AppRunner(app, handler_cancellation=True, shutdown_timeout=2)
    await runner.setup()
    last_error = None
    for port in ports:
        sites = []
        try:
            for address in dict.fromkeys((host, lan_host or host)):
                site = web.TCPSite(runner, address, port)
                sites.append(site)
                await site.start()
                port = runner.addresses[0][1]
        except OSError as error:
            last_error = error
            for site in reversed(sites):
                if site in runner.sites:
                    await site.stop()
        else:
            return runner, port
    await runner.cleanup()
    raise RuntimeError(f"No available local port: {last_error}")
