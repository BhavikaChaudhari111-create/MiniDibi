from dataclasses import dataclass

KEYWORDS = {
    "SELECT", "INSERT", "INTO", "VALUES", "FROM", "WHERE",
    "CREATE", "TABLE", "UPDATE", "SET", "DELETE",
    "BEGIN", "COMMIT", "ROLLBACK", "AND", "INT", "TEXT",
}

# Longer symbols must be checked before shorter ones
SYMBOLS = ["<=", ">=", "!=", "<>", "*", ",", "(", ")", "=", "<", ">", ";"]


class TokenizeError(Exception):
    pass


@dataclass(frozen=True)
class Token:
    type: str   # KEYWORD, IDENT, NUMBER, STRING, SYMBOL
    value: object
    pos: int    # position in the original text, for error messages


def tokenize(text):
    tokens = []
    i = 0
    n = len(text)

    while i < n:
        ch = text[i]

        # whitespace
        if ch.isspace():
            i += 1
            continue

        # string literal: 'text', with '' meaning one quote inside
        if ch == "'":
            start = i
            i += 1
            chars = []
            while True:
                if i >= n:
                    raise TokenizeError(f"Unterminated string starting at position {start}")
                if text[i] == "'":
                    if i + 1 < n and text[i + 1] == "'":
                        chars.append("'")
                        i += 2
                        continue
                    i += 1
                    break
                chars.append(text[i])
                i += 1
            tokens.append(Token("STRING", "".join(chars), start))
            continue

        # number (a leading minus is allowed)
        if ch.isdigit() or (ch == "-" and i + 1 < n and text[i + 1].isdigit()):
            start = i
            i += 1
            while i < n and text[i].isdigit():
                i += 1
            tokens.append(Token("NUMBER", int(text[start:i]), start))
            continue

        # word: keyword or identifier
        if ch.isalpha() or ch == "_":
            start = i
            while i < n and (text[i].isalnum() or text[i] == "_"):
                i += 1
            word = text[start:i]
            if word.upper() in KEYWORDS:
                tokens.append(Token("KEYWORD", word.upper(), start))
            else:
                tokens.append(Token("IDENT", word, start))
            continue

        # symbols
        for sym in SYMBOLS:
            if text.startswith(sym, i):
                tokens.append(Token("SYMBOL", sym, i))
                i += len(sym)
                break
        else:
            raise TokenizeError(f"Unexpected character {ch!r} at position {i}")

    return tokens