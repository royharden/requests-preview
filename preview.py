"""Bounded synthetic Requests preparation; no transport or diagnostic output."""

import json

import requests

URL = "https://example.invalid/items"
ERROR = '{"error":"INVALID_INPUT"}'


def _string(value):
    return type(value) is str and 0 < len(value) <= 128 and value.isascii()


def _valid(raw):
    if type(raw) is not dict or set(raw) != {"method", "url", "headers"}:
        return False
    if not _string(raw["method"]) or raw["method"] != "GET":
        return False
    if not _string(raw["url"]) or raw["url"] != URL:
        return False
    headers = raw["headers"]
    if type(headers) is not dict or set(headers) not in (
        {"Accept"}, {"Accept", "Authorization"}
    ):
        return False
    for value in headers.values():
        if not _string(value) or "\r" in value or "\n" in value:
            return False
    return headers["Accept"] == "application/json"


def preview(raw):
    """Return compact JSON. Invalid input and preparation errors share one result.

    The boundary accepts plain JSON-shaped dictionaries, with case-sensitive keys.
    It never returns the PreparedRequest or forwards raw values into diagnostics.
    """
    try:
        if not _valid(raw):
            return ERROR
        prepared = requests.Request(
            method="GET", url=URL, headers=dict(raw["headers"])
        ).prepare()
        return json.dumps(
            {
                "method": prepared.method,
                "path": "/items",
                "authorization_present": "Authorization" in prepared.headers,
                "accept": prepared.headers["Accept"],
            },
            separators=(",", ":"),
        )
    except Exception:
        # Return a constant, never re-raise or chain upstream exception details.
        return ERROR
