"""Content-addressable object store, modelled on real Git.

Every object is stored as:  "<type> <size>\\0<payload>"
and named by the SHA-1 of those exact bytes, fanned out into
objects/xx/yyyy... directories. Same idea as Git, none of the
compression/packfiles -- plain files so I can cat them while learning.
"""

import hashlib
import os


class ObjectError(RuntimeError):
    pass


def hash_object(obj_type: str, payload: bytes) -> str:
    header = f"{obj_type} {len(payload)}\0".encode()
    return hashlib.sha1(header + payload).hexdigest()


class ObjectStore:
    def __init__(self, objects_dir):
        self.objects_dir = objects_dir

    def _path(self, sha):
        return os.path.join(self.objects_dir, sha[:2], sha[2:])

    def write(self, obj_type: str, payload: bytes) -> str:
        sha = hash_object(obj_type, payload)
        path = self._path(sha)
        if os.path.exists(path):
            return sha  # content-addressed: same content, same file
        os.makedirs(os.path.dirname(path), exist_ok=True)
        header = f"{obj_type} {len(payload)}\0".encode()
        tmp = path + ".tmp"
        with open(tmp, "wb") as handle:
            handle.write(header + payload)
        os.replace(tmp, path)
        return sha

    def read(self, sha):
        """Return (type, payload). Verifies size and hash on the way out."""
        path = self._path(sha)
        if not os.path.exists(path):
            raise ObjectError(f"object not found: {sha}")
        with open(path, "rb") as handle:
            raw = handle.read()
        header, sep, payload = raw.partition(b"\0")
        if not sep:
            raise ObjectError(f"corrupt object {sha}: missing header")
        try:
            obj_type, size = header.decode().split(" ")
            size = int(size)
        except (ValueError, UnicodeDecodeError) as exc:
            raise ObjectError(f"corrupt object {sha}: bad header") from exc
        if size != len(payload):
            raise ObjectError(
                f"corrupt object {sha}: header says {size} bytes, "
                f"found {len(payload)}"
            )
        if hash_object(obj_type, payload) != sha:
            raise ObjectError(f"corrupt object {sha}: hash mismatch")
        return obj_type, payload

    def exists(self, sha):
        return os.path.exists(self._path(sha))


# --- payload formats -------------------------------------------------
# tree:   one line per entry, "<mode> <type> <sha>\t<name>"
# commit: header lines (tree/parent/author/time), blank line, message

def format_tree(entries) -> bytes:
    """entries: iterable of (mode, type, sha, name). Sorted by name,
    like Git, so the same directory always hashes the same."""
    lines = [
        f"{mode} {obj_type} {sha}\t{name}"
        for mode, obj_type, sha, name in sorted(entries, key=lambda e: e[3])
    ]
    return ("\n".join(lines) + ("\n" if lines else "")).encode()


def parse_tree(payload: bytes):
    entries = []
    for line in payload.decode().splitlines():
        meta, _, name = line.partition("\t")
        mode, obj_type, sha = meta.split(" ")
        entries.append((mode, obj_type, sha, name))
    return entries


def format_commit(tree_sha, parent_sha, author, timestamp, message) -> bytes:
    lines = [f"tree {tree_sha}"]
    if parent_sha:
        lines.append(f"parent {parent_sha}")
    lines.append(f"author {author} {int(timestamp)}")
    lines.append("")
    lines.append(message.rstrip("\n"))
    return ("\n".join(lines) + "\n").encode()


def parse_commit(payload: bytes):
    header, _, message = payload.decode().partition("\n\n")
    commit = {"parent": None, "message": message.strip()}
    for line in header.splitlines():
        key, _, value = line.partition(" ")
        if key == "author":
            name, _, ts = value.rpartition(" ")
            commit["author"] = name
            commit["timestamp"] = int(ts)
        else:
            commit[key] = value
    if "tree" not in commit:
        raise ObjectError("commit object has no tree")
    return commit
