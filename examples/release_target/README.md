# Reference Release Target Service

This directory contains a real FastAPI HTTP reference service used by Reflex Node's Edge Runtime to demonstrate autonomous release recovery on an actual process and port.

## Files
- `service.py`: Real FastAPI application serving `/health` and `/version`.
- `release_manifest.json`: The candidate release manifest (initially points to `rev_v1.0.0` with optional feature `advanced_analytics_v2` causing HTTP 503).
- `last_good_manifest.json`: The known-good baseline manifest (`rev_v0.9.9` with no failing optional features, returning HTTP 200).

## Health Contract
- When `release_manifest.json` contains `"advanced_analytics_v2"`, `GET /health` returns:
  `HTTP 503 {"status": "unhealthy", "revision": "rev_v1.0.0", "failed_component": "advanced_analytics_v2", "reason_code": "OPTIONAL_COMPONENT_CONFIG_MISSING"}`
- When `release_manifest.json` is restored to `rev_v0.9.9` (or `advanced_analytics_v2` is removed), `GET /health` returns:
  `HTTP 200 {"status": "healthy", "revision": "rev_v0.9.9", "active_features": []}`
