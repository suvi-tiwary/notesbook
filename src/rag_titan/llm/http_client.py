"""
Lightweight HTTP client for LLM API calls using only the Python standard library.

Uses urllib so it has zero external dependencies and runs anywhere.
"""

import json
import urllib.error
import urllib.request


def post_json(url, payload, headers=None, timeout=60):
    """
    Send a POST request with a JSON body and return the decoded JSON response.

    Args:
        url: target endpoint URL.
        payload: dict to serialize as JSON.
        headers: optional dict of HTTP headers.
        timeout: seconds to wait before timing out (default: 60).

    Returns:
        Dict parsed from JSON response.
    """
    req_headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if headers:
        req_headers.update(headers)

    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=req_headers, method="POST")

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
            return json.loads(body)
    except urllib.error.HTTPError as error:
        detail = _read_error_detail(error)
        raise RuntimeError(f"API request to {url} failed (HTTP {error.code}): {detail}") from error
    except (urllib.error.URLError, OSError) as error:
        raise RuntimeError(f"Could not reach {url}: {error}") from error


def _read_error_detail(error):
    """Extract error description from the response body if present."""
    try:
        body = error.read().decode("utf-8")
        parsed = json.loads(body)
        if isinstance(parsed, dict):
            err = parsed.get("error")
            if isinstance(err, dict) and "message" in err:
                return err["message"]
            if isinstance(err, str):
                return err
            return parsed.get("message") or parsed.get("detail") or body
        return body
    except Exception:
        return str(error.reason)
