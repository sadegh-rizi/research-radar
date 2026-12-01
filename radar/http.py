"""Shared HTTP session with retries and a polite User-Agent."""
from __future__ import annotations

import time

import requests

_session: requests.Session | None = None
_contact = ""


def configure(contact_email: str = "") -> None:
    global _contact, _session
    _contact = contact_email
    _session = None


def session() -> requests.Session:
    global _session
    if _session is None:
        _session = requests.Session()
        ua = "research-radar/0.1"
        if _contact:
            ua += f" (mailto:{_contact})"
        _session.headers["User-Agent"] = ua
    return _session


def get(url: str, params: dict | None = None, headers: dict | None = None,
        retries: int = 4, timeout: int = 30, ok404: bool = False) -> requests.Response | None:
    """GET with exponential backoff on 429/5xx. Returns None on 404 when ok404."""
    delay = 2.0
    for attempt in range(retries + 1):
        try:
            r = session().get(url, params=params, headers=headers, timeout=timeout)
        except requests.RequestException:
            if attempt == retries:
                raise
            time.sleep(delay)
            delay *= 2
            continue
        if r.status_code == 404 and ok404:
            return None
        if r.status_code == 429 or r.status_code >= 500:
            if attempt == retries:
                r.raise_for_status()
            wait = float(r.headers.get("Retry-After", delay))
            time.sleep(min(wait, 60))
            delay *= 2
            continue
        r.raise_for_status()
        return r
    return None
