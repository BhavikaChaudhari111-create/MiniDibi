import os

PAGE_SIZE = 4096


class Pager:
    def __init__(self, filename):
        # Create the file if it doesn't exist, otherwise open it
        mode = "r+b" if os.path.exists(filename) else "w+b"
        self.file = open(filename, mode)

        # Work out how many pages the file already has
        self.file.seek(0, os.SEEK_END)
        file_size = self.file.tell()
        if file_size % PAGE_SIZE != 0:
            raise ValueError("Corrupt database file: size is not a multiple of page size")
        self.num_pages = file_size // PAGE_SIZE

    def read_page(self, page_num):
        if page_num >= self.num_pages:
            raise IndexError(f"Page {page_num} does not exist")
        self.file.seek(page_num * PAGE_SIZE)
        return self.file.read(PAGE_SIZE)

    def write_page(self, page_num, data):
        if len(data) != PAGE_SIZE:
            raise ValueError(f"Page data must be exactly {PAGE_SIZE} bytes")
        self.file.seek(page_num * PAGE_SIZE)
        self.file.write(data)
        self.file.flush()
        if page_num >= self.num_pages:
            self.num_pages = page_num + 1

    def allocate_page(self):
        # Add a new empty page at the end and return its number
        page_num = self.num_pages
        self.write_page(page_num, bytes(PAGE_SIZE))
        return page_num

    def close(self):
        self.file.flush()
        os.fsync(self.file.fileno())
        self.file.close()