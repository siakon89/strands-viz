import pytest

from strands_viz.serve.repository.jsonl_file import BLOCK_SIZE, JsonlFile


def file_with(tmp_path, content: bytes) -> JsonlFile:
    path = tmp_path / "run.jsonl"
    path.write_bytes(content)
    return JsonlFile(path)


def test_first_line_is_without_its_newline(tmp_path):
    assert file_with(tmp_path, b"one\ntwo\n").first_line() == b"one"


@pytest.mark.parametrize("content", [b"", b"half a li"], ids=["empty file", "line still being written"])
def test_there_is_no_first_line_before_the_first_newline(tmp_path, content):
    assert file_with(tmp_path, content).first_line() == b""


@pytest.mark.parametrize(
    ("content", "last"),
    [
        (b"one\n", b"one"),
        (b"one\ntwo\nthree\n", b"three"),
        (b"one\ntwo\nthr", b"two"),  # the last line is still being written
        (b"one\n\n", b""),
        (b"", b""),
        (b"half a li", b""),
    ],
    ids=["one line", "several lines", "unfinished last line", "blank last line", "empty file", "no newline at all"],
)
def test_last_line_is_the_last_complete_one(tmp_path, content, last):
    assert file_with(tmp_path, content).last_line() == last


@pytest.mark.parametrize("length", [BLOCK_SIZE - 1, BLOCK_SIZE, BLOCK_SIZE + 1, 3 * BLOCK_SIZE + 17])
def test_last_line_can_be_longer_than_a_block(tmp_path, length):
    long = b"x" * length

    assert file_with(tmp_path, b"first\n" + long + b"\n").last_line() == long
    assert file_with(tmp_path, b"first\n" + long + b"\nunfinished").last_line() == long
    assert file_with(tmp_path, long + b"\n").last_line() == long


def test_last_line_when_the_file_is_a_whole_number_of_blocks(tmp_path):
    line = b"y" * (BLOCK_SIZE - 1)

    assert file_with(tmp_path, line + b"\n" + line + b"\n").last_line() == line


def test_read_from_an_offset_includes_a_line_still_being_written(tmp_path):
    file = file_with(tmp_path, b"one\ntwo\nthr")

    assert file.read_from(0) == b"one\ntwo\nthr"
    assert file.read_from(4) == b"two\nthr"
    assert file.read_from(11) == b""
