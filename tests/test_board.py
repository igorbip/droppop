import asyncio

import pytest

from board import Board


def test_add_text_newest_first():
    b = Board()
    a = b.add_text("first", source="pc")
    c = b.add_text("second", source="phone")
    assert [i.id for i in b.items] == [c.id, a.id]
    assert b.items[0].kind == "text"
    assert b.items[0].text == "second"
    assert b.items[0].source == "phone"


def test_add_text_strips_outer_whitespace():
    b = Board()
    assert b.add_text("  код 1234 \n", source="pc").text == "код 1234"


def test_add_text_keeps_inner_newlines():
    b = Board()
    assert b.add_text(" line1\nline2 ", source="phone").text == "line1\nline2"


def test_add_text_unwraps_wrapped_uri():
    wrapped = "https://example.test/share?message=hello\n  &language=en#sec\n  tion"
    b = Board()
    assert b.add_text(wrapped, source="pc").text == "https://example.test/share?message=hello&language=en#section"


def test_add_text_keeps_url_list_and_prose():
    b = Board()
    urls = "https://a.example/1\nhttps://b.example/2"
    assert b.add_text(urls, source="pc").text == urls
    prose = "смотри ссылку:\nhttps://a.example/1"
    assert b.add_text(prose, source="pc").text == prose


def test_add_file_records_name_and_size(tmp_path):
    f = tmp_path / "фото отчёт.jpg"
    f.write_bytes(b"x" * 1234)
    b = Board()
    item = b.add_file(str(f), source="pc")
    assert item.kind == "file"
    assert item.name == "фото отчёт.jpg"
    assert item.size == 1234
    assert b.get(item.id) is item


def test_remove():
    b = Board()
    item = b.add_text("bye", source="pc")
    assert b.remove(item.id)
    assert b.items == []
    assert not b.remove("nope")


@pytest.mark.parametrize("name, can_open", [("Photo.JPEG", True), ("clip.MOV", True), ("clip.mov.exe", False)])
def test_desktop_media_can_open_without_deleting_files(tmp_path, name, can_open):
    path = tmp_path / name
    path.write_bytes(b"file content")
    board = Board()
    item = board.add_file(str(path), source="phone")

    assert item.to_dict()["open_media"] is can_open
    assert board.remove(item.id)
    assert path.read_bytes() == b"file content"


def test_on_change_callback():
    seen = []
    b = Board()
    b.on_change = lambda: seen.append(len(b.items))
    b.add_text("a", source="pc")
    item = b.add_text("b", source="phone")
    b.remove(item.id)
    assert seen == [1, 2, 1]


def test_subscriber_gets_events():
    async def run():
        b = Board()
        q = b.subscribe()
        item = b.add_text("hello", source="phone")
        b.remove(item.id)
        ev1 = q.get_nowait()
        ev2 = q.get_nowait()
        assert ev1["op"] == "add" and ev1["item"]["text"] == "hello"
        assert ev2["op"] == "remove" and ev2["id"] == item.id
        b.unsubscribe(q)
        b.add_text("ignored", source="pc")
        assert q.empty()

    asyncio.run(run())


def test_unique_ids():
    b = Board()
    ids = {b.add_text(str(n), source="pc").id for n in range(50)}
    assert len(ids) == 50
