import hashlib
import os
import tempfile
import unittest

from minigit.objects import (
    ObjectError, ObjectStore, format_commit, format_tree, hash_object,
    parse_commit, parse_tree,
)


class TestHashing(unittest.TestCase):
    def test_blob_hash_matches_real_git_formula(self):
        # Git: sha1("blob <len>\0<content>"). "hello\n" is a known value.
        expected = hashlib.sha1(b"blob 6\0hello\n").hexdigest()
        self.assertEqual(hash_object("blob", b"hello\n"), expected)
        self.assertEqual(
            expected, "ce013625030ba8dba906f756967f9e9ca394464a"
        )

    def test_same_content_same_hash(self):
        self.assertEqual(hash_object("blob", b"x"), hash_object("blob", b"x"))

    def test_type_changes_hash(self):
        self.assertNotEqual(
            hash_object("blob", b"x"), hash_object("tree", b"x")
        )


class TestObjectStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = ObjectStore(os.path.join(self.tmp.name, "objects"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_write_read_round_trip(self):
        sha = self.store.write("blob", b"some content")
        self.assertEqual(self.store.read(sha), ("blob", b"some content"))

    def test_write_is_idempotent(self):
        first = self.store.write("blob", b"dup")
        second = self.store.write("blob", b"dup")
        self.assertEqual(first, second)

    def test_missing_object_raises(self):
        with self.assertRaises(ObjectError):
            self.store.read("0" * 40)

    def test_corrupted_object_detected(self):
        sha = self.store.write("blob", b"original")
        path = os.path.join(self.tmp.name, "objects", sha[:2], sha[2:])
        with open(path, "wb") as handle:
            handle.write(b"blob 8\0tampered")  # same length, wrong hash
        with self.assertRaises(ObjectError):
            self.store.read(sha)


class TestPayloadFormats(unittest.TestCase):
    def test_tree_round_trip_and_sorting(self):
        entries = [
            ("100644", "blob", "a" * 40, "z.txt"),
            ("100644", "blob", "b" * 40, "a.txt"),
        ]
        parsed = parse_tree(format_tree(entries))
        self.assertEqual([e[3] for e in parsed], ["a.txt", "z.txt"])

    def test_empty_tree(self):
        self.assertEqual(parse_tree(format_tree([])), [])

    def test_commit_round_trip(self):
        payload = format_commit("t" * 40, "p" * 40, "Prat", 1234567,
                                "first commit")
        commit = parse_commit(payload)
        self.assertEqual(commit["tree"], "t" * 40)
        self.assertEqual(commit["parent"], "p" * 40)
        self.assertEqual(commit["author"], "Prat")
        self.assertEqual(commit["timestamp"], 1234567)
        self.assertEqual(commit["message"], "first commit")

    def test_root_commit_has_no_parent(self):
        commit = parse_commit(
            format_commit("t" * 40, None, "Prat", 1, "root")
        )
        self.assertIsNone(commit["parent"])


if __name__ == "__main__":
    unittest.main()
