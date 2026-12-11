"""One JSON POST, with a timeout, and errors that do not echo the body.

The request body can contain a vault password. The response can too.
Neither is logged, and neither is copied into the exception text.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from backend.guard.errors import ProviderError

_MAX_BYTES = 65_536


def post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    timeout: float,
    provider: str,
) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(_MAX_BYTES + 1)
    except TimeoutError:
        raise ProviderError(f"{provider} did not answer before the timeout.") from None
    except urllib.error.HTTPError as exc:
        raise ProviderError(f"{provider} returned HTTP {exc.code}.") from None
    except urllib.error.URLError:
        raise ProviderError(f"{provider} could not be reached.") from None
    if len(raw) > _MAX_BYTES:
        raise ProviderError(f"{provider} returned a reply that was too long.")
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        raise ProviderError(f"{provider} returned a response the game could not read.") from None
    if not isinstance(parsed, dict):
        raise ProviderError(f"{provider} returned a response the game could not read.")
    return parsed
