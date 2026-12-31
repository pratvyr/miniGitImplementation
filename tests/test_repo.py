import os
import tempfile
import unittest

from minigit.repo import Repo, RepoError


class RepoTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.repo = Repo.init(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, relpath, text):
        full = os.path.join(self.root, relpath)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as handle:
            handle.write(text)


class TestInit(RepoTestCase):
    def test_double_init_raises(self):
        with self.assertRaises(RepoError):
            Repo.init(self.root)

    def test_open_non_repo_raises(self):
        with tempfile.TemporaryDirectory() as other:
            with self.assertRaises(RepoError):
                Repo.open(other)

    def test_fresh_repo_has_no_head_or_history(self):
        self.assertIsNone(self.repo.head())
        self.assertEqual(self.repo.log(), [])


class TestAddCommitLog(RepoTestCase):
    def test_commit_and_log(self):
        self.write("hello.txt", "hello\n")
        self.repo.add("hello.txt")
        sha = self.repo.commit("first commit", timestamp=1000)
        history = self.repo.log()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["sha"], sha)
        self.assertEqual(history[0]["message"], "first commit")

    def test_second_commit_links_to_parent(self):
        self.write("a.txt", "one\n")
        self.repo.add("a.txt")
        first = self.repo.commit("one", timestamp=1000)
        self.write("a.txt", "two\n")
        self.repo.add("a.txt")
        self.repo.commit("two", timestamp=2000)
        history = self.repo.log()
        self.assertEqual([c["message"] for c in history], ["two", "one"])
        self.assertEqual(history[0]["parent"], first)

    def test_commit_without_staging_raises(self):
        with self.assertRaises(RepoError):
            self.repo.commit("nothing here")

    def test_unchanged_tree_commit_raises(self):
        self.write("a.txt", "same\n")
        self.repo.add("a.txt")
        self.repo.commit("first", timestamp=1000)
        with self.assertRaises(RepoError):
            self.repo.commit("again", timestamp=2000)

    def test_empty_message_raises(self):
        self.write("a.txt", "x\n")
        self.repo.add("a.txt")
        with self.assertRaises(RepoError):
            self.repo.commit("   ")

    def test_add_missing_file_raises(self):
        with self.assertRaises(RepoError):
            self.repo.add("nope.txt")

    def test_add_outside_repo_raises(self):
        with self.assertRaises(RepoError):
            self.repo.add("../outside.txt")

    def test_subdirectory_files_commit(self):
        self.write("src/main.py", "print('hi')\n")
        self.write("README.md", "# hi\n")
        self.repo.add("src/main.py")
        self.repo.add("README.md")
        self.repo.commit("nested", timestamp=1000)
        self.assertEqual(
            set(self.repo.head_files()), {"src/main.py", "README.md"}
        )


class TestStatusDiff(RepoTestCase):
    def test_status_categories(self):
        self.write("tracked.txt", "v1\n")
        self.repo.add("tracked.txt")
        self.repo.commit("v1", timestamp=1000)
        self.write("tracked.txt", "v2\n")       # modified, not staged
        self.write("new.txt", "new\n")
        self.repo.add("new.txt")                # staged
        self.write("untracked.txt", "???\n")    # untracked
        status = self.repo.status()
        self.assertEqual(status["modified"], ["tracked.txt"])
        self.assertEqual(status["staged"], ["new.txt"])
        self.assertEqual(status["untracked"], ["untracked.txt"])

    def test_clean_status_after_commit(self):
        self.write("a.txt", "x\n")
        self.repo.add("a.txt")
        self.repo.commit("clean", timestamp=1000)
        status = self.repo.status()
        self.assertEqual(status, {"staged": [], "modified": [],
                                  "untracked": []})

    def test_diff_shows_changed_lines(self):
        self.write("a.txt", "line one\nline two\n")
        self.repo.add("a.txt")
        self.write("a.txt", "line one\nline 2\n")
        output = self.repo.diff("a.txt")
        self.assertIn("-line two", output)
        self.assertIn("+line 2", output)

    def test_diff_no_changes_is_empty(self):
        self.write("a.txt", "same\n")
        self.repo.add("a.txt")
        self.assertEqual(self.repo.diff("a.txt"), "")

    def test_diff_unstaged_raises(self):
        self.write("a.txt", "x\n")
        with self.assertRaises(RepoError):
            self.repo.diff("a.txt")


if __name__ == "__main__":
    unittest.main()
