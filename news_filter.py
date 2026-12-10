import hashlib
import re
import unicodedata

from database import normalize_for_comparison


_FINANCIAL_TERMS = (
    r"\bforex\b", r"\bfx\b", r"\bcurrenc(?:y|ies)\b",
    r"\bexchange rate\b", r"\bcentral bank\b",
    r"\bbanking (?:sector|stocks)\b",
    r"\binterest rates?\b", r"\binflation\b", r"\b(?:cpi|pce)\b",
    r"\bgdp\b", r"\beconom(?:y|ic|ics)\b", r"\bstocks?\b",
    r"\bequities\b", r"\bshare (?:price|prices)\b", r"\bstock market\b",
    r"\bbonds?\b", r"\btreasur(?:y|ies)\b", r"\byields?\b",
    r"\b(?:fed|federal reserve|ecb|boe|boj|rba|snb)\b",
    r"\bmonetary policy\b", r"\bpayrolls?\b", r"\bunemployment\b",
    r"\bjobs report\b", r"\bcommodity\b", r"\bcommodities\b",
    r"\bgold\b", r"\bcrude oil\b", r"\bbitcoin\b", r"\bcrypto(?:currency)?\b",
    r"\b(?:dollar|usd|eur|gbp|jpy|chf|aud|cad|nzd|yen|euro|sterling)\b",
    r"\b(?:oil|brent|wti|opec|nasdaq|ethereum|etf|fomc|nfp)\b",
    r"\bs&p\b", r"\bdow jones\b", r"\btariffs?\b",
    r"\brate (?:cut|hike)s?\b", r"\brisk[- ]off\b", r"\brisk[- ]on\b",
)
_FINANCIAL_PATTERN = re.compile("|".join(_FINANCIAL_TERMS), re.IGNORECASE)
_PERSIAN_TERMS = (
    "فارکس", "بازار ارز", "نرخ ارز", "ارز", "دلار", "یورو", "پوند",
    "ین ژاپن", "بانک مرکزی", "نرخ بهره", "تورم", "شاخص قیمت",
    "تولید ناخالص داخلی", "اقتصاد", "بورس", "سهام", "اوراق",
    "بازده اوراق", "فدرال رزرو", "طلا", "نفت", "بیت کوین",
    "ارز دیجیتال", "نقدینگی", "سیاست پولی", "اشتغال",
)
_PERSIAN_SUFFIXES = ("ها", "های", "ی", "ای", "را", "و")


def _persian_token_matches(token, term):
    return token == term or any(
        token == term + suffix for suffix in _PERSIAN_SUFFIXES
    )


def normalize_news(text):
    normalized = normalize_for_comparison(text)
    return normalized


def is_financially_relevant(text):
    normalized = unicodedata.normalize("NFKC", text or "").casefold()
    normalized = normalized.replace("ي", "ی").replace("ك", "ک")
    normalized = normalized.replace("\u200c", " ")
    if _FINANCIAL_PATTERN.search(normalized):
        return True

    tokens = re.findall(r"[\w]+", normalized)
    if any(
        " " not in term and _persian_token_matches(token, term)
        for token in tokens
        for term in _PERSIAN_TERMS
    ):
        return True
    for term in _PERSIAN_TERMS:
        phrase = term.split()
        if len(phrase) < 2:
            continue
        for start in range(len(tokens) - len(phrase) + 1):
            if all(
                _persian_token_matches(tokens[start + offset], word)
                for offset, word in enumerate(phrase)
            ):
                return True
    return False


def fingerprint(text):
    normalized = normalize_news(text)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
