"""
Word filter for user-entered free text (issue #51, App Store moderation #23).

contains_blocked_word(text): NFKC-normalise + casefold, split into words, and
match the in-repo list (blocked_words.txt) as whole words or whole phrases only.
No substring or leetspeak matching, so "Scunthorpe" passes. Lives outside
routes/ so Discord code can import it.
"""
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

_LIST = Path(__file__).with_name('blocked_words.txt')


def _words(text: str) -> str:
    """' word word ' — normalised, padded so phrase matches land on word edges."""
    norm = unicodedata.normalize('NFKC', text or '').casefold()
    return ' ' + ' '.join(re.findall(r'\w+', norm)) + ' '


@lru_cache(maxsize=1)
def _blocked() -> tuple:
    entries = (line.split('#', 1)[0].strip() for line in _LIST.read_text('utf-8').splitlines())
    return tuple(_words(e) for e in entries if e)


def contains_blocked_word(text) -> bool:
    words = _words(str(text or ''))
    return any(b in words for b in _blocked())


def blocked_word_error(text, label: str):
    """A field-specific error that never repeats the word, or None."""
    if contains_blocked_word(text):
        return f"{label} contains a word that isn't allowed. Please choose different wording."
    return None
