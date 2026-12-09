import struct

from minidb.pager import Pager, PAGE_SIZE
from minidb.row import serialize_row, deserialize_row, ROW_SIZE

ROWS_PER_PAGE = PAGE_SIZE // ROW_SIZE  # 14
HEADER_FORMAT = "<I"  # one unsigned 4-byte int: number of rows


class Table:
    def __init__(self, filename):
        self.pager = Pager(filename)

        if self.pager.num_pages == 0:
            self.pager.allocate_page()
            self.num_rows = 0
            self._save_header()
        else:
            header = self.pager.read_page(0)
            (self.num_rows,) = struct.unpack_from(HEADER_FORMAT, header, 0)

    def _save_header(self):
        header = struct.pack(HEADER_FORMAT, self.num_rows)
        header += bytes(PAGE_SIZE - len(header))
        self.pager.write_page(0, header)

    def _locate(self, row_num):
        page_num = 1 + row_num // ROWS_PER_PAGE
        offset = (row_num % ROWS_PER_PAGE) * ROW_SIZE
        return page_num, offset

    def insert(self, row_id, username, email):
        data = serialize_row(row_id, username, email)

        page_num, offset = self._locate(self.num_rows)
        if page_num >= self.pager.num_pages:
            self.pager.allocate_page()

        page = bytearray(self.pager.read_page(page_num))
        page[offset : offset + ROW_SIZE] = data
        self.pager.write_page(page_num, bytes(page))

        self.num_rows += 1
        self._save_header()

    def get_row(self, row_num):
        if not 0 <= row_num < self.num_rows:
            raise IndexError(f"Row {row_num} does not exist")
        page_num, offset = self._locate(row_num)
        page = self.pager.read_page(page_num)
        return deserialize_row(page[offset : offset + ROW_SIZE])

    def select_all(self):
        return [self.get_row(i) for i in range(self.num_rows)]

    def close(self):
        self.pager.close()