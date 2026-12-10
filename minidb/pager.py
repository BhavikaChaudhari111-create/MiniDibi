import os
import struct
import zlib

PAGE_SIZE = 4096
WAL_MAGIC = b"WAL1"
COMMIT_MAGIC = b"CMIT"


class SimulatedCrash(Exception):
    """Raised on purpose by tests to imitate a power failure."""


class Pager:
    def __init__(self, filename):
        self.filename = filename
        self.wal_filename = filename + "-wal"
        self.dirty = {}        # page number -> bytes, changes not yet committed
        self.crash_at = None   # used by tests only

        mode = "r+b" if os.path.exists(filename) else "w+b"
        self.file = open(filename, mode)

        self._recover()

        self.file.seek(0, os.SEEK_END)
        file_size = self.file.tell()
        if file_size % PAGE_SIZE != 0:
            raise ValueError("Corrupt database file: size is not a multiple of page size")
        self._disk_pages = file_size // PAGE_SIZE
        self.num_pages = self._disk_pages

    # ---------- reading and writing pages (in memory until commit) ----------

    def read_page(self, page_num):
        if page_num >= self.num_pages:
            raise IndexError(f"Page {page_num} does not exist")
        if page_num in self.dirty:
            return self.dirty[page_num]
        if page_num >= self._disk_pages:
            return bytes(PAGE_SIZE)
        self.file.seek(page_num * PAGE_SIZE)
        return self.file.read(PAGE_SIZE)

    def write_page(self, page_num, data):
        if len(data) != PAGE_SIZE:
            raise ValueError(f"Page data must be exactly {PAGE_SIZE} bytes")
        self.dirty[page_num] = bytes(data)
        if page_num >= self.num_pages:
            self.num_pages = page_num + 1

    def allocate_page(self):
        page_num = self.num_pages
        self.write_page(page_num, bytes(PAGE_SIZE))
        return page_num

    # ---------- transactions ----------

    def commit(self):
        if not self.dirty:
            return
        self._write_wal()
        self._maybe_crash("after_wal")
        self._apply(self.dirty, crash_hooks=True)
        self._maybe_crash("after_apply")
        os.remove(self.wal_filename)
        self.dirty.clear()
        self._disk_pages = self.num_pages

    def rollback(self):
        self.dirty.clear()
        self.num_pages = self._disk_pages

    def _maybe_crash(self, point):
        if self.crash_at == point:
            raise SimulatedCrash(point)

    def _write_wal(self):
        body = struct.pack("<4sI", WAL_MAGIC, len(self.dirty))
        for page_num, data in sorted(self.dirty.items()):
            body += struct.pack("<I", page_num) + data
        full = body + struct.pack("<4sI", COMMIT_MAGIC, zlib.crc32(body))

        with open(self.wal_filename, "wb") as f:
            if self.crash_at == "wal_partial":
                f.write(full[: len(full) // 2])
                f.flush()
                raise SimulatedCrash("wal_partial")
            f.write(full)
            f.flush()
            os.fsync(f.fileno())

    def _apply(self, pages, crash_hooks=False):
        for i, (page_num, data) in enumerate(sorted(pages.items())):
            self.file.seek(page_num * PAGE_SIZE)
            self.file.write(data)
            if crash_hooks and i == 0:
                self._maybe_crash("mid_apply")
        self.file.flush()
        os.fsync(self.file.fileno())

    # ---------- crash recovery ----------

    def _recover(self):
        if not os.path.exists(self.wal_filename):
            return
        pages = self._read_valid_wal()
        if pages is not None:
            self._apply(pages)  # replay a fully committed transaction
        os.remove(self.wal_filename)  # incomplete logs are simply discarded

    def _read_valid_wal(self):
        """Return {page: bytes} if the log is complete and intact, else None."""
        with open(self.wal_filename, "rb") as f:
            data = f.read()
        if len(data) < 16:
            return None
        magic, count = struct.unpack_from("<4sI", data, 0)
        if magic != WAL_MAGIC:
            return None
        record = 4 + PAGE_SIZE
        expected = 8 + count * record + 8
        if len(data) != expected:
            return None
        trailer_magic, crc = struct.unpack_from("<4sI", data, expected - 8)
        if trailer_magic != COMMIT_MAGIC or crc != zlib.crc32(data[: expected - 8]):
            return None
        pages = {}
        for i in range(count):
            offset = 8 + i * record
            (page_num,) = struct.unpack_from("<I", data, offset)
            pages[page_num] = data[offset + 4 : offset + record]
        return pages

    def close(self):
        if self.file.closed:  # already "crashed" or closed
            return
        self.commit()
        self.file.flush()
        os.fsync(self.file.fileno())
        self.file.close()