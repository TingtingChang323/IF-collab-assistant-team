"""Verbatim quote matching that ignores look-alike characters.

gpt-oss:20b sometimes writes U+2011 (non-breaking hyphen) or curly quotes where the transcript has the ASCII
character, which made an otherwise exact quote fail every check and loop until the context filled (2026-12-03).
Each look-alike maps to exactly one character, so positions in the folded text equal positions in the original.
"""

_LOOKALIKES = str.maketrans(
    {chr(c): "-" for c in (0x2010, 0x2011, 0x2012, 0x2013, 0x2014, 0x2212)}
    | {chr(c): " " for c in (0x00A0, 0x2007, 0x202F)}
    | {chr(0x2018): "'", chr(0x2019): "'", chr(0x201C): '"', chr(0x201D): '"'})


def fold(text: str) -> str:
    return text.translate(_LOOKALIKES)


def find_verbatim(quote: str, source: str) -> str | None:
    """The part of `source` that `quote` copies, in the source's own characters, or None if it is not a copy."""
    if not quote:
        return None
    i = fold(source).find(fold(quote))
    return source[i:i + len(quote)] if i >= 0 else None
