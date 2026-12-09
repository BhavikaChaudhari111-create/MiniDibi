import struct

# "<"    = little-endian, no padding between fields
# "I"    = unsigned 4-byte integer (id)
# "32s"  = 32 raw bytes (username)
# "255s" = 255 raw bytes (email)
ROW_FORMAT = "<I32s255s"
ROW_SIZE = struct.calcsize(ROW_FORMAT)  # 291

USERNAME_MAX = 32
EMAIL_MAX = 255


def serialize_row(row_id, username, email):
    """Turn (id, username, email) into exactly ROW_SIZE bytes."""
    if not 0 <= row_id < 2**32:
        raise ValueError("id must be between 0 and 4294967295")

    username_bytes = username.encode("utf-8")
    email_bytes = email.encode("utf-8")

    # struct would silently cut long text, so we check ourselves
    if len(username_bytes) > USERNAME_MAX:
        raise ValueError(f"username too long (max {USERNAME_MAX} bytes)")
    if len(email_bytes) > EMAIL_MAX:
        raise ValueError(f"email too long (max {EMAIL_MAX} bytes)")

    # struct pads short text with zero bytes automatically
    return struct.pack(ROW_FORMAT, row_id, username_bytes, email_bytes)


def deserialize_row(data):
    """Turn ROW_SIZE bytes back into (id, username, email)."""
    if len(data) != ROW_SIZE:
        raise ValueError(f"row data must be exactly {ROW_SIZE} bytes")

    row_id, username_bytes, email_bytes = struct.unpack(ROW_FORMAT, data)

    # remove the zero-byte padding, then decode back to text
    username = username_bytes.rstrip(b"\x00").decode("utf-8")
    email = email_bytes.rstrip(b"\x00").decode("utf-8")
    return row_id, username, email