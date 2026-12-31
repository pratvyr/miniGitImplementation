"""Command line interface.

    python -m minigit.cli init [dir]
    python -m minigit.cli add <file>...
    python -m minigit.cli commit -m "message"
    python -m minigit.cli log
    python -m minigit.cli status
    python -m minigit.cli diff <file>
"""

import argparse
import sys
import time

from .repo import Repo, RepoError


def main(argv=None):
    parser = argparse.ArgumentParser(prog="minigit")
    parser.add_argument("--repo", default=".", help="repository directory")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    add = sub.add_parser("add")
    add.add_argument("files", nargs="+")
    commit = sub.add_parser("commit")
    commit.add_argument("-m", "--message", required=True)
    commit.add_argument("--author", default="Prat")
    sub.add_parser("log")
    sub.add_parser("status")
    diff = sub.add_parser("diff")
    diff.add_argument("file")
    args = parser.parse_args(argv)

    try:
        if args.command == "init":
            Repo.init(args.repo)
            print(f"Initialised empty minigit repository in {args.repo}/.minigit")
            return 0
        repo = Repo.open(args.repo)
        if args.command == "add":
            for path in args.files:
                print(f"staged {path} ({repo.add(path)[:8]})")
        elif args.command == "commit":
            sha = repo.commit(args.message, author=args.author)
            print(f"[{sha[:8]}] {args.message}")
        elif args.command == "log":
            history = repo.log()
            if not history:
                print("No commits yet.")
            for commit in history:
                when = time.strftime(
                    "%Y-%m-%d %H:%M", time.localtime(commit["timestamp"])
                )
                print(f"commit {commit['sha']}")
                print(f"Author: {commit['author']}  Date: {when}")
                print(f"\n    {commit['message']}\n")
        elif args.command == "status":
            status = repo.status()
            for label in ("staged", "modified", "untracked"):
                print(f"{label}:")
                for path in status[label]:
                    print(f"  {path}")
                if not status[label]:
                    print("  (none)")
        elif args.command == "diff":
            output = repo.diff(args.file)
            print(output if output else "No differences.")
    except RepoError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
