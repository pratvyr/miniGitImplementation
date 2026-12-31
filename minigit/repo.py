"""Repository operations: init / add / commit / log / status / diff.

Layout inside a working tree:
    .minigit/objects/   content-addressable store (see objects.py)
    .minigit/index.json staged paths -> blob sha
    .minigit/HEAD       sha of the latest commit (empty before first)

Deliberately missing vs real Git: branches, merging, checkout,
remotes, .gitignore handling. One linear history, flat file names
(subdirectories work via nested trees, but there is no rename
detection or anything fancy).
"""

import difflib
import json
import os
import time

from .objects import (
    ObjectError, ObjectStore, format_commit, format_tree,
    hash_object, parse_commit, parse_tree,
)

REPO_DIR = ".minigit"


class RepoError(RuntimeError):
    pass


class Repo:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        self.git_dir = os.path.join(self.root, REPO_DIR)
        self.store = ObjectStore(os.path.join(self.git_dir, "objects"))
        self.index_path = os.path.join(self.git_dir, "index.json")
        self.head_path = os.path.join(self.git_dir, "HEAD")

    # -- setup -------------------------------------------------------
    @classmethod
    def init(cls, root):
        repo = cls(root)
        if os.path.exists(repo.git_dir):
            raise RepoError(f"already a minigit repository: {root}")
        os.makedirs(os.path.join(repo.git_dir, "objects"))
        repo._save_index({})
        with open(repo.head_path, "w", encoding="utf-8") as handle:
            handle.write("")
        return repo

    @classmethod
    def open(cls, root):
        repo = cls(root)
        if not os.path.isdir(repo.git_dir):
            raise RepoError(f"not a minigit repository: {root} (run init first)")
        return repo

    # -- index / HEAD -------------------------------------------------
    def _load_index(self):
        if not os.path.exists(self.index_path):
            return {}
        with open(self.index_path, encoding="utf-8") as handle:
            return json.load(handle)

    def _save_index(self, index):
        with open(self.index_path, "w", encoding="utf-8") as handle:
            json.dump(index, handle, indent=2, sort_keys=True)

    def head(self):
        with open(self.head_path, encoding="utf-8") as handle:
            return handle.read().strip() or None

    def _set_head(self, sha):
        with open(self.head_path, "w", encoding="utf-8") as handle:
            handle.write(sha + "\n")

    # -- staging ------------------------------------------------------
    def _relpath(self, path):
        full = os.path.abspath(os.path.join(self.root, path))
        rel = os.path.relpath(full, self.root)
        if rel.startswith("..") or rel.startswith(REPO_DIR):
            raise RepoError(f"path is outside the repository: {path}")
        return rel.replace(os.sep, "/")

    def add(self, path):
        rel = self._relpath(path)
        full = os.path.join(self.root, rel)
        if not os.path.isfile(full):
            raise RepoError(f"no such file: {path}")
        with open(full, "rb") as handle:
            sha = self.store.write("blob", handle.read())
        index = self._load_index()
        index[rel] = sha
        self._save_index(index)
        return sha

    # -- commit -------------------------------------------------------
    def _write_tree(self, files):
        """files: {relative/path: blob_sha} -> tree sha (recursive)."""
        entries = []
        subdirs = {}
        for path, sha in files.items():
            if "/" in path:
                head, _, rest = path.partition("/")
                subdirs.setdefault(head, {})[rest] = sha
            else:
                entries.append(("100644", "blob", sha, path))
        for name, sub_files in subdirs.items():
            entries.append(("040000", "tree", self._write_tree(sub_files), name))
        return self.store.write("tree", format_tree(entries))

    def commit(self, message, author="Prat", timestamp=None):
        if not message.strip():
            raise RepoError("commit message must not be empty")
        index = self._load_index()
        if not index:
            raise RepoError("nothing staged - add files first")
        tree_sha = self._write_tree(index)
        parent = self.head()
        if parent:
            parent_tree = parse_commit(self.store.read(parent)[1])["tree"]
            if parent_tree == tree_sha:
                raise RepoError("nothing to commit - tree unchanged")
        payload = format_commit(
            tree_sha, parent, author,
            time.time() if timestamp is None else timestamp, message,
        )
        sha = self.store.write("commit", payload)
        self._set_head(sha)
        return sha

    # -- history ------------------------------------------------------
    def log(self):
        history = []
        sha = self.head()
        seen = set()
        while sha:
            if sha in seen:
                raise ObjectError(f"cycle in commit history at {sha}")
            seen.add(sha)
            obj_type, payload = self.store.read(sha)
            if obj_type != "commit":
                raise ObjectError(f"{sha} is a {obj_type}, not a commit")
            commit = parse_commit(payload)
            commit["sha"] = sha
            history.append(commit)
            sha = commit["parent"]
        return history

    def _tree_files(self, tree_sha, prefix=""):
        files = {}
        for _mode, obj_type, sha, name in parse_tree(self.store.read(tree_sha)[1]):
            path = f"{prefix}{name}"
            if obj_type == "tree":
                files.update(self._tree_files(sha, prefix=path + "/"))
            else:
                files[path] = sha
        return files

    def head_files(self):
        head = self.head()
        if not head:
            return {}
        tree_sha = parse_commit(self.store.read(head)[1])["tree"]
        return self._tree_files(tree_sha)

    # -- status / diff --------------------------------------------------
    def status(self):
        """Return dict with staged / modified / untracked path lists."""
        index = self._load_index()
        committed = self.head_files()
        staged = sorted(
            p for p in set(index) | set(committed)
            if index.get(p) != committed.get(p)
        )
        modified, untracked = [], []
        for dirpath, dirnames, filenames in os.walk(self.root):
            if REPO_DIR in dirnames:
                dirnames.remove(REPO_DIR)
            for name in filenames:
                rel = os.path.relpath(
                    os.path.join(dirpath, name), self.root
                ).replace(os.sep, "/")
                if rel not in index:
                    untracked.append(rel)
                    continue
                with open(os.path.join(dirpath, name), "rb") as handle:
                    if hash_object("blob", handle.read()) != index[rel]:
                        modified.append(rel)
        return {
            "staged": staged,
            "modified": sorted(modified),
            "untracked": sorted(untracked),
        }

    def diff(self, path):
        """Unified diff of a file: staged version vs working copy."""
        rel = self._relpath(path)
        index = self._load_index()
        if rel not in index:
            raise RepoError(f"{path} is not staged - add it first")
        staged_text = self.store.read(index[rel])[1].decode(errors="replace")
        full = os.path.join(self.root, rel)
        if not os.path.isfile(full):
            raise RepoError(f"no such file: {path}")
        with open(full, encoding="utf-8", errors="replace") as handle:
            working_text = handle.read()
        lines = difflib.unified_diff(
            staged_text.splitlines(keepends=True),
            working_text.splitlines(keepends=True),
            fromfile=f"a/{rel} (staged)",
            tofile=f"b/{rel} (working)",
        )
        return "".join(lines)
