from __future__ import annotations

from typing import Any

from . import ru, uz

LOCALES: dict[str, dict[str, Any]] = {
    "uz": uz.TEXTS,
    "ru": ru.TEXTS,
}


def t(lang: str, key: str, **kwargs: Any) -> str:
    """Fetch a localized string and format placeholders if provided."""
    bundle = LOCALES.get(lang, uz.TEXTS)
    value = bundle.get(key) or uz.TEXTS.get(key, key)
    if isinstance(value, str) and kwargs:
        return value.format(**kwargs)
    return str(value)


def get_list(lang: str, key: str) -> list[str]:
    """Fetch a localized list of quick-reply options."""
    bundle = LOCALES.get(lang, uz.TEXTS)
    value = bundle.get(key) or uz.TEXTS.get(key, [])
    return list(value)
