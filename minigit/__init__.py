"""A small Git-like version control system, built to learn how Git works."""

from .objects import ObjectStore, hash_object
from .repo import Repo, RepoError

__all__ = ["ObjectStore", "hash_object", "Repo", "RepoError"]
