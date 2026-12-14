"""Splitting of field names into lowercase words."""

import re

_WORD = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")


def words_of(name: str) -> frozenset[str]:
    """Return the lowercase words of a name in camel case or snake case."""
    return frozenset(word.lower() for word in _WORD.findall(name))
