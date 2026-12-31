# Mini Git Implementation

A small Git-like version control system in pure Python, built to
understand what Git is actually doing under the hood. Content-
addressable object store, blobs/trees/commits, staging index, linear
history — the core ideas, minus about fifteen years of features.

The blob hashing follows Git's exact formula
(`sha1("blob <len>\0<content>")`), so `hello\n` hashes to the same
`ce013625...` it does in real Git. Tree and commit payloads are my own
simpler text formats, chosen so I can `cat` the objects while learning
instead of decoding Git's binary tree format.

## Commands

```bash
python -m minigit.cli init
python -m minigit.cli add hello.txt
python -m minigit.cli commit -m "first commit"
python -m minigit.cli status
python -m minigit.cli diff hello.txt
python -m minigit.cli log
```

Use `--repo <dir>` before the subcommand to operate on another
directory. Python 3.10+, standard library only.

## Actual session

```
$ python -m minigit.cli init
Initialised empty minigit repository in ./.minigit
$ printf 'hello world\n' > hello.txt
$ python -m minigit.cli add hello.txt
staged hello.txt (3b18e512)
$ python -m minigit.cli commit -m "first commit"
[446b1d14] first commit
$ printf 'hello world\nsecond line\n' > hello.txt
$ python -m minigit.cli status
staged:
  (none)
modified:
  hello.txt
untracked:
  (none)
$ python -m minigit.cli diff hello.txt
--- a/hello.txt (staged)
+++ b/hello.txt (working)
@@ -1 +1,2 @@
 hello world
+second line
```

## Layout

- `minigit/objects.py` — object store: hashing, fan-out directories
  (`objects/xx/yyyy...`), integrity checks on read (size + hash),
  tree/commit payload formats
- `minigit/repo.py` — init/add/commit/log/status/diff; index is a
  JSON file mapping paths to blob hashes, HEAD is a file with the
  latest commit hash
- `minigit/cli.py` — argparse front end

Repository state lives in `.minigit/` inside the working tree.

## What's deliberately missing

Branches, merging, checkout/restore, remotes, `.gitignore`, rename
detection, compression, packfiles. One linear history. Adding
branches next is the obvious step — HEAD becoming a ref to a branch
file instead of a raw hash is most of the work.
