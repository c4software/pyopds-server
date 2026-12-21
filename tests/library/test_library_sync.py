"""Library metadata database: syncs of the EPUB folder."""
import hashlib
import importlib
import os
import sqlite3
import tempfile
import unittest
from unittest import mock
from support import create_epub  # noqa: F401  (first: test database, project on sys.path)


class TestLibrarySync(unittest.TestCase):
    """Library metadata stored in SQLite (controllers/library/store.py): one sync rule, restarts without reading EPUBs."""

    def setUp(self):
        self.library_dir = tempfile.TemporaryDirectory()
        self.db_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.library_dir.cleanup)
        self.addCleanup(self.db_dir.cleanup)
        self.library = importlib.import_module('controllers.library.store')
        self.opds = importlib.import_module('controllers.catalog.opds')
        self.db_path = os.path.join(self.db_dir.name, 'library.db')
        create_epub(self.path('a.epub'), 'Alpha', 'Author One', date='2020-01-01')
        create_epub(self.path('sub/b.epub'), 'Beta', 'Author Two')

    def path(self, name):
        path = os.path.join(self.library_dir.name, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        return path

    def open_library(self):
        return self.library.Library(self.library_dir.name, self.db_path)

    def test_koreader_first_sample_starts_at_zero(self):
        """A 1 KiB file contributes its entire first block."""
        index = importlib.import_module('controllers.library.index')
        data = bytes(range(256)) * 4
        path = self.path('sample.bin')
        with open(path, 'wb') as f:
            f.write(data)
        self.assertEqual(index.koreader_partial_md5(path), hashlib.md5(data).hexdigest())

    def test_koreader_binary_and_legacy_ids_survive_restart(self):
        """Both IDs resolve after upgrading a v1 cache without touching the EPUB."""
        path = self.path('a.epub')
        with open(path, 'rb') as f:
            data = f.read()
        # KOReader samples at 0, 1024, 4096, ...; older servers started at 256.
        tail = data[1024:2048] + data[4096:5120]
        self.assertLess(len(data), 16384)
        current = hashlib.md5(data[:1024] + tail).hexdigest()
        legacy = hashlib.md5(data[256:1280] + tail).hexdigest()
        with mock.patch.object(self.library, 'SCHEMA_VERSION', 1):
            self.open_library().sync()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("UPDATE books SET document = ?, meta = '{}' WHERE path = 'a.epub'", (legacy,))
        self.assertEqual(self.open_library().snapshot.books[path].document, current)
        snapshot = self.open_library().snapshot
        self.assertEqual(snapshot.by_key[current], path)
        self.assertEqual(snapshot.by_key[legacy], path)
        index = importlib.import_module('controllers.library.index')
        self.assertEqual(index.document_hashes(path)[:2], [current, legacy])

    def test_browser_resume_after_binary_id_upgrade(self):
        """A newer Kindle push supersedes old browser progress, not a manual link."""
        storage = importlib.import_module('controllers.sync.storage')
        sync = storage.SyncStorage(os.path.join(self.db_dir.name, 'sync.db'))
        path = self.path('a.epub')
        current, legacy = self.library.binary_document_ids(path)
        sync.remember_document('u', legacy, {'library_path': 'a.epub', 'filename': 'a.epub'})

        def push(document, device, percentage, at):
            with mock.patch.object(storage, 'now_seconds', return_value=at):
                sync.store_progress('u', dict(document=document, device=device, device_id=device,
                                              percentage=percentage, progress=str(percentage)))

        push(legacy, 'web-0123456789abcdef', 0.15, 100)
        self.assertEqual(sync.epub_document('u', path, 'a.epub'), legacy)
        push(current, 'kindle', 0.65, 200)
        self.assertEqual(sync.epub_document('u', path, 'a.epub'), current)
        self.assertEqual(sync.latest_progress('u', legacy)['percentage'], 0.15)
        push(legacy, 'web-0123456789abcdef', 0.7, 300)
        self.assertEqual(sync.epub_document('u', path, 'a.epub'), legacy)
        sync.remember_document('u', current, {'filename': 'a.epub'})
        sync.set_info('u', current, {'library_path': 'a.epub'})
        self.assertEqual(sync.epub_document('u', path, 'a.epub'), current)
        sync.set_info('u', current, {'library_path': None})
        self.assertEqual(sync.epub_document('u', path, 'a.epub'), legacy)
        sync.set_info('u', 'other', {'library_path': 'a.epub'})
        self.assertEqual(sync.epub_document('u', path, 'a.epub'), 'other')

    def test_sync_reads_only_new_modified_and_removed_books(self):
        library = self.open_library()
        snapshot = library.snapshot
        self.assertEqual(sorted(book.title for book in snapshot.books.values()), ['Alpha', 'Beta'])
        self.assertEqual(snapshot.books[self.path('a.epub')].info()['year'], '2020')
        # Nothing changed: no EPUB opened, same snapshot
        with mock.patch.object(self.opds.BookMetadata, 'extract_epub_info', side_effect=AssertionError('read again')):
            self.assertEqual(library.sync()['total'], 2)
        self.assertIs(library.snapshot, snapshot)
        # Added, modified (size or date) and removed books
        create_epub(self.path('c.epub'), 'Gamma', 'Author One')
        create_epub(self.path('a.epub'), 'Alpha 2', 'Author One')
        os.utime(self.path('a.epub'), (1_000_000_000, 1_000_000_000))
        os.remove(self.path('sub/b.epub'))
        result = library.sync()
        self.assertEqual((result['added'], result['updated'], result['removed'], result['total']), (1, 1, 1, 2))
        self.assertGreater(library.snapshot.version, snapshot.version)
        self.assertEqual(sorted(book.title for book in library.snapshot.books.values()), ['Alpha 2', 'Gamma'])
        self.assertEqual(library.snapshot.catalog.authors, {'Author One': [self.path('a.epub'), self.path('c.epub')]})

    def test_restart_reads_the_database_not_the_epubs(self):
        self.open_library().sync()
        with mock.patch.object(self.opds.BookMetadata, 'extract_epub_info', side_effect=AssertionError('read again')):
            library = self.open_library()
            self.assertEqual(sorted(book.title for book in library.snapshot.books.values()), ['Alpha', 'Beta'])
            self.assertEqual(library.sync()['added'], 0)
        # Another library in the same database: its books are read again
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        create_epub(os.path.join(other.name, 'z.epub'), 'Zeta', 'Author Z')
        library = self.library.Library(other.name, self.db_path)
        self.assertEqual([book.title for book in library.snapshot.books.values()], ['Zeta'])


if __name__ == '__main__':
    unittest.main()
