"""HTTP Health Check module for Reflex Edge Runtime."""
import time
import json
import asyncio
import urllib.request
import urllib.error
from urllib.parse import urlparse
from typing import Optional, Dict, Any
from app.edge.models import HealthCheckResult


def validate_health_url(url: str) -> str:
    """
    Validates that the target health URL strictly uses http and points to loopback.
    Rejects malformed hostnames, remote domains, and non-http schemes.
    """
    parsed = urlparse(url)
    if parsed.scheme.lower() != "http":
        raise ValueError(f"Invalid health URL scheme '{parsed.scheme}'. Only 'http' loopback is permitted.")
    hostname = (parsed.hostname or "").lower()
    if hostname not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError(f"Invalid health URL hostname '{hostname}'. Must be loopback (127.0.0.1, localhost, or ::1).")
    return url


def _sync_http_get(url: str, timeout_seconds: float) -> tuple[int, str, Optional[Dict[str, Any]], Optional[str]]:
    """Performs synchronous loopback HTTP GET request."""
    try:
        validate_health_url(url)
    except Exception as e:
        return 0, "", None, str(e)

    req = urllib.request.Request(
        url,
        headers={"User-Agent": "ReflexNode-EdgeHealthChecker/1.0", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as response:
            status_code = response.getcode()
            body_bytes = response.read()
            body_str = body_bytes.decode("utf-8", errors="ignore")
            try:
                parsed_json = json.loads(body_str)
            except Exception:
                parsed_json = None
            return status_code, body_str, parsed_json, None
    except urllib.error.HTTPError as e:
        status_code = e.code
        body_bytes = e.read()
        body_str = body_bytes.decode("utf-8", errors="ignore")
        try:
            parsed_json = json.loads(body_str)
        except Exception:
            parsed_json = None
        return status_code, body_str, parsed_json, None
    except Exception as e:
        return 0, "", None, str(e)


async def check_http_health(
    url: str,
    expected_status: int = 200,
    timeout_seconds: float = 10.0,
    max_retries: int = 4,
    retry_delay_seconds: float = 0.5,
) -> HealthCheckResult:
    """
    Asynchronously queries the target HTTP health endpoint on loopback.
    Retries up to max_retries if connection is refused (service starting up).
    """
    # Strict validation upfront
    try:
        validate_health_url(url)
    except Exception as e:
        return HealthCheckResult(
            url=url,
            status_code=0,
            is_healthy=False,
            latency_ms=0.0,
            response_json=None,
            raw_text="",
            error=str(e),
            timestamp=time.time(),
        )

    last_error = None
    last_status = 0
    last_raw = ""
    last_json = None
    t0 = time.time()

    for attempt in range(max_retries):
        t_req = time.time()
        status_code, raw_text, response_json, err = await asyncio.to_thread(_sync_http_get, url, timeout_seconds)
        latency_ms = (time.time() - t_req) * 1000.0

        if err is None:
            is_healthy = (status_code == expected_status)
            return HealthCheckResult(
                url=url,
                status_code=status_code,
                is_healthy=is_healthy,
                latency_ms=latency_ms,
                response_json=response_json,
                raw_text=raw_text,
                error=None,
                timestamp=time.time(),
            )
        
        last_error = err
        last_status = status_code
        last_raw = raw_text
        last_json = response_json

        # Connection error: wait before retry
        if attempt < max_retries - 1:
            await asyncio.sleep(retry_delay_seconds * (1.5 ** attempt))

    return HealthCheckResult(
        url=url,
        status_code=last_status or 503,
        is_healthy=False,
        latency_ms=(time.time() - t0) * 1000.0,
        response_json=last_json,
        raw_text=last_raw,
        error=last_error,
        timestamp=time.time(),
    )
