import pytest
from minidb.row import serialize_row, deserialize_row, ROW_SIZE


def test_row_size_is_291():
    assert ROW_SIZE == 291


def test_serialized_row_has_fixed_size():
    data = serialize_row(1, "ravi", "ravi@mail.com")
    assert len(data) == ROW_SIZE


def test_round_trip():
    row = (1, "ravi", "ravi@mail.com")
    assert deserialize_row(serialize_row(*row)) == row


def test_max_length_username_allowed():
    name = "a" * 32
    assert deserialize_row(serialize_row(5, name, "x@y.com"))[1] == name


def test_username_too_long_rejected():
    with pytest.raises(ValueError):
        serialize_row(1, "a" * 33, "x@y.com")


def test_email_too_long_rejected():
    with pytest.raises(ValueError):
        serialize_row(1, "ravi", "a" * 256)


def test_negative_id_rejected():
    with pytest.raises(ValueError):
        serialize_row(-1, "ravi", "x@y.com")


def test_unicode_text():
    row = (2, "रवि", "ravi@mail.com")
    assert deserialize_row(serialize_row(*row)) == row