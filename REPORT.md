# Report — Mini Git Implementation

Date: 2026-12-30
Author: Prat (2nd-year BTech ECE, DTU)

## Objective

Rebuild Git's core from scratch — content-addressable storage,
blobs/trees/commits, a staging index, history — well enough to explain
every piece, as a CS fundamentals project.

## How it works

- Every object is stored as `<type> <size>\0<payload>` in a file named
  by its SHA-1, fanned out as `objects/xx/yyyy...`. Reads verify both
  the size header and the hash, so corruption is detected, not served.
- Blobs use Git's exact hashing formula (verified against the known
  `hello\n` -> `ce013625...` value). Trees are sorted text lines of
  `mode type sha<TAB>name`; commits are header lines
  (tree/parent/author/time), a blank line, and the message. These are
  simpler than Git's binary formats on purpose — inspectable beats
  compatible for learning.
- `add` hashes file content into the store and records path -> blob
  sha in `.minigit/index.json`. `commit` builds nested trees from the
  index, refuses empty messages and unchanged trees, and advances
  `.minigit/HEAD`. `log` walks parent pointers. `status` compares
  committed tree vs index vs working files. `diff` is a unified diff
  of staged vs working content via `difflib`.

## Tests actually run

`python -m unittest discover -s tests` — **27 tests, all passing**
(Python 3.12). Coverage: Git-compatible blob hash, store round-trip
and idempotence, missing/corrupted object detection, tree/commit
payload round-trips, double-init and non-repo errors, commit parent
linking, unchanged-tree and empty-message rejection, adding files
outside the repo, nested subdirectory trees, status categories
(staged/modified/untracked), and diff output.

Also exercised end-to-end through the CLI in a scratch directory
(init -> add -> commit -> modify -> status -> diff -> commit -> log);
the session in the README is that real run.

## Honest limitations

- Single linear history: no branches, merge, checkout, or restore.
  You can record history but not yet travel through it.
- No deletion staging (`add` of a removed file), no `.gitignore`,
  no rename detection, file modes are always `100644`.
- Objects are stored uncompressed, one file each — fine for learning,
  wasteful at scale. No packfiles, no remotes, no partial hashing of
  large files (whole file is read into memory).
- Author identity is a plain name string; no email/config system.

## Next steps

1. Branches: HEAD as a symbolic ref, `branch`/`checkout` commands.
2. `restore` a file from a commit (first real use of stored blobs).
3. Staged deletions and a basic `.minigitignore`.
4. Compare object files side by side with a real `.git` directory.
