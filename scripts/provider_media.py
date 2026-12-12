#!/usr/bin/env python3
"""Credential-isolated, bounded retrieval for immutable provider media outputs."""

from __future__ import annotations

import re


MAX_MEDIA_BYTES = 512 * 1024 * 1024
CHUNK_BYTES = 1024 * 1024


class ProviderMediaError(RuntimeError):
    """A provider media URL could not be retrieved without weakening controls."""


def download_provider_media(url: str) -> bytes:
    """Download one HTTPS output by exact byte ranges with no API credentials.

    A fresh unauthenticated request is deliberate: Atlas prediction polling uses
    a bearer-authenticated session, while completed outputs are hosted on a
    separate signed media URL. Reusing the API session would disclose its bearer
    header to that host. Byte ranges also avoid a single indefinitely trickling
    buffered response and prove the assembled size before persistence.
    """
    if not isinstance(url, str) or not url.startswith("https://"):
        raise ProviderMediaError("provider media URL must use HTTPS")
    try:
        import requests
    except ModuleNotFoundError as exc:
        raise ProviderMediaError("requests is unavailable") from exc

    probe = requests.get(
        url,
        headers={"Range": "bytes=0-0"},
        timeout=(30, 60),
    )
    match = re.fullmatch(r"bytes 0-0/(\d+)", probe.headers.get("Content-Range", ""))
    if probe.status_code != 206 or match is None or len(probe.content) != 1:
        raise ProviderMediaError(
            "provider media host does not expose a valid one-byte range probe"
        )
    total = int(match.group(1))
    if total < 12 or total > MAX_MEDIA_BYTES:
        raise ProviderMediaError(
            f"provider media size is outside the governed range: {total}"
        )

    content = bytearray(probe.content)
    for start in range(1, total, CHUNK_BYTES):
        end = min(start + CHUNK_BYTES - 1, total - 1)
        response = requests.get(
            url,
            headers={"Range": f"bytes={start}-{end}"},
            timeout=(30, 90),
        )
        expected_range = f"bytes {start}-{end}/{total}"
        expected_size = end - start + 1
        if (
            response.status_code != 206
            or response.headers.get("Content-Range") != expected_range
            or len(response.content) != expected_size
        ):
            raise ProviderMediaError(
                f"provider media range retrieval failed at bytes {start}-{end}"
            )
        content.extend(response.content)
    if len(content) != total:
        raise ProviderMediaError(
            "provider media range assembly changed the advertised size"
        )
    return bytes(content)
