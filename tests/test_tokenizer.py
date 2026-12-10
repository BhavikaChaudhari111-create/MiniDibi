import pytest

from minidb.tokenizer import Token, TokenizeError, tokenize


def kinds(text):
    return [(t.type, t.value) for t in tokenize(text)]


def test_empty_input():
    assert tokenize("") == []
    assert tokenize("   \n\t ") == []


def test_select_statement():
    assert kinds("SELECT * FROM users WHERE id = 5;") == [
        ("KEYWORD", "SELECT"),
        ("SYMBOL", "*"),
        ("KEYWORD", "FROM"),
        ("IDENT", "users"),
        ("KEYWORD", "WHERE"),
        ("IDENT", "id"),
        ("SYMBOL", "="),
        ("NUMBER", 5),
        ("SYMBOL", ";"),
    ]


def test_keywords_are_case_insensitive():
    assert kinds("select") == [("KEYWORD", "SELECT")]
    assert kinds("SeLeCt") == [("KEYWORD", "SELECT")]


def test_identifiers_keep_their_case():
    assert kinds("MyTable") == [("IDENT", "MyTable")]


def test_insert_statement():
    assert kinds("INSERT INTO users VALUES (1, 'ravi', 'ravi@mail.com')") == [
        ("KEYWORD", "INSERT"),
        ("KEYWORD", "INTO"),
        ("IDENT", "users"),
        ("KEYWORD", "VALUES"),
        ("SYMBOL", "("),
        ("NUMBER", 1),
        ("SYMBOL", ","),
        ("STRING", "ravi"),
        ("SYMBOL", ","),
        ("STRING", "ravi@mail.com"),
        ("SYMBOL", ")"),
    ]


def test_string_with_spaces_and_keywords_inside():
    assert kinds("'select from where'") == [("STRING", "select from where")]


def test_escaped_quote_in_string():
    assert kinds("'it''s'") == [("STRING", "it's")]


def test_empty_string():
    assert kinds("''") == [("STRING", "")]


def test_unterminated_string_rejected():
    with pytest.raises(TokenizeError):
        tokenize("'oops")


def test_two_character_symbols():
    assert [v for _, v in kinds("a <= 1 >= 2 != 3 <> 4")
            if _ == "SYMBOL"] == ["<=", ">=", "!=", "<>"]


def test_single_character_comparisons():
    assert [v for t, v in kinds("a < 1 > 2 = 3") if t == "SYMBOL"] == ["<", ">", "="]


def test_negative_number():
    assert kinds("-42") == [("NUMBER", -42)]


def test_no_spaces_needed_around_symbols():
    assert kinds("(1,2)") == [
        ("SYMBOL", "("), ("NUMBER", 1), ("SYMBOL", ","),
        ("NUMBER", 2), ("SYMBOL", ")"),
    ]


def test_unexpected_character_rejected():
    with pytest.raises(TokenizeError):
        tokenize("SELECT @ FROM users")


def test_token_positions():
    tokens = tokenize("ab  cd")
    assert tokens[0] == Token("IDENT", "ab", 0)
    assert tokens[1] == Token("IDENT", "cd", 4)