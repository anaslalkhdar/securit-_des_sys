#!/usr/bin/env python3
"""Remove raw JWTs from saved Keycloak responses before publishing."""
from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "docs" / "outputs"
TOKEN_KEYS = {"access_token", "refresh_token", "id_token"}


def redact(value):
    if isinstance(value, dict):
        redacted = {}
        for key, item in value.items():
            if key in TOKEN_KEYS and isinstance(item, str) and item.count(".") == 2:
                redacted[key] = "<redacted-jwt>"
            else:
                redacted[key] = redact(item)
        return redacted
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def main() -> None:
    for path in OUT.glob("*.json"):
        if path.name.endswith(".local.json"):
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps(redact(data), indent=2) + "\n", encoding="utf-8")
        print(f"sanitized {path.name}")


if __name__ == "__main__":
    main()
