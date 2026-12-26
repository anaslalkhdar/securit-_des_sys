#!/usr/bin/env python3
"""Reproduce the Postman tests requested in Part 1 and Part 2."""
from __future__ import annotations

import base64
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "outputs"
OUT.mkdir(parents=True, exist_ok=True)

KEYCLOAK = "http://localhost:8080"
REALM = "bdcc-realm"
TOKEN_URL = f"{KEYCLOAK}/realms/{REALM}/protocol/openid-connect/token"
CLIENT_ID = "ecom-client"
SECRET_FILE = OUT / "client-secret.local.txt"


def http(method: str, url: str, data=None, headers=None, form=False):
    headers = dict(headers or {})
    body = None
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode()
            headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
        else:
            body = json.dumps(data).encode()
            headers.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode()
            parsed = json.loads(raw) if raw else None
            return resp.status, parsed, raw
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode()
        try:
            parsed = json.loads(raw) if raw else None
        except json.JSONDecodeError:
            parsed = raw
        return exc.code, parsed, raw


def b64url_decode(segment: str) -> dict:
    padding = "=" * (-len(segment) % 4)
    return json.loads(base64.urlsafe_b64decode(segment + padding))


def decode_jwt(token: str) -> dict:
    header_b64, payload_b64, _sig = token.split(".")
    return {
        "header": b64url_decode(header_b64),
        "payload": b64url_decode(payload_b64),
    }


def save(name: str, content) -> None:
    path = OUT / name
    if isinstance(content, (dict, list)):
        path.write_text(json.dumps(content, indent=2), encoding="utf-8")
    else:
        path.write_text(str(content), encoding="utf-8")


def admin_token() -> str:
    status, body, _ = http(
        "POST",
        f"{KEYCLOAK}/realms/master/protocol/openid-connect/token",
        {
            "grant_type": "password",
            "client_id": "admin-cli",
            "username": "admin",
            "password": "admin",
        },
        form=True,
    )
    if status != 200:
        raise RuntimeError(f"Admin login failed: {status} {body}")
    return body["access_token"]


def update_realm_tokens(access_lifespan: int, sso_idle: int, revoke_refresh: bool) -> dict:
    token = admin_token()
    status, realm, _ = http(
        "GET",
        f"{KEYCLOAK}/admin/realms/{REALM}",
        headers={"Authorization": f"Bearer {token}"},
    )
    if status != 200:
        raise RuntimeError(f"Cannot read realm: {status} {realm}")
    realm["accessTokenLifespan"] = access_lifespan
    realm["ssoSessionIdleTimeout"] = sso_idle
    realm["ssoSessionMaxLifespan"] = max(sso_idle, access_lifespan)
    realm["revokeRefreshToken"] = revoke_refresh
    realm["refreshTokenMaxReuse"] = 0
    status, body, raw = http(
        "PUT",
        f"{KEYCLOAK}/admin/realms/{REALM}",
        realm,
        headers={"Authorization": f"Bearer {token}"},
    )
    if status not in (200, 204):
        raise RuntimeError(f"Cannot update realm: {status} {raw}")
    status, realm, _ = http(
        "GET",
        f"{KEYCLOAK}/admin/realms/{REALM}",
        headers={"Authorization": f"Bearer {token}"},
    )
    return {
        "accessTokenLifespan": realm.get("accessTokenLifespan"),
        "ssoSessionIdleTimeout": realm.get("ssoSessionIdleTimeout"),
        "ssoSessionMaxLifespan": realm.get("ssoSessionMaxLifespan"),
        "revokeRefreshToken": realm.get("revokeRefreshToken"),
        "refreshTokenMaxReuse": realm.get("refreshTokenMaxReuse"),
    }


def main() -> int:
    secret = SECRET_FILE.read_text(encoding="utf-8").strip()
    report = []

    def log(line: str) -> None:
        print(line)
        report.append(line)

    # Restore default-like values first so analysis matches the course defaults as closely as possible.
    defaults = update_realm_tokens(300, 1800, False)
    save("00-token-defaults.json", defaults)
    log(f"Default token settings restored: {defaults}")

    # 9.1 Password grant
    status, tokens, raw = http(
        "POST",
        TOKEN_URL,
        {
            "grant_type": "password",
            "client_id": CLIENT_ID,
            "client_secret": secret,
            "username": "user1",
            "password": "1234",
        },
        form=True,
    )
    save("01-password-grant.json", tokens if isinstance(tokens, dict) else {"status": status, "body": raw})
    log(f"9.1 password grant user1 -> HTTP {status}")
    if status != 200:
        save("rapport-tests.txt", "\n".join(report))
        return 1

    access = tokens["access_token"]
    refresh = tokens["refresh_token"]
    log(f"    expires_in={tokens.get('expires_in')} refresh_expires_in={tokens.get('refresh_expires_in')} token_type={tokens.get('token_type')}")

    # 9.2 Decode JWTs
    access_decoded = decode_jwt(access)
    refresh_decoded = decode_jwt(refresh)
    save("02-access-token-decoded.json", access_decoded)
    save("02-refresh-token-decoded.json", refresh_decoded)
    log("9.2 access token header/payload:")
    log(json.dumps(access_decoded, indent=2))
    log("9.2 refresh token header/payload:")
    log(json.dumps(refresh_decoded, indent=2))

    # 9.3 Refresh token
    status, refreshed, raw = http(
        "POST",
        TOKEN_URL,
        {
            "grant_type": "refresh_token",
            "client_id": CLIENT_ID,
            "client_secret": secret,
            "refresh_token": refresh,
        },
        form=True,
    )
    save("03-refresh-token-grant.json", refreshed if isinstance(refreshed, dict) else {"status": status, "body": raw})
    log(f"9.3 refresh_token grant -> HTTP {status}")
    if status == 200:
        log(f"    new expires_in={refreshed.get('expires_in')} new refresh_expires_in={refreshed.get('refresh_expires_in')}")

    # 9.4 Client credentials
    status, client_tokens, raw = http(
        "POST",
        TOKEN_URL,
        {
            "grant_type": "client_credentials",
            "client_id": CLIENT_ID,
            "client_secret": secret,
        },
        form=True,
    )
    save("04-client-credentials.json", client_tokens if isinstance(client_tokens, dict) else {"status": status, "body": raw})
    log(f"9.4 client_credentials -> HTTP {status}")
    if status == 200:
        save("04-client-credentials-access-decoded.json", decode_jwt(client_tokens["access_token"]))
        log(f"    expires_in={client_tokens.get('expires_in')} has_refresh={('refresh_token' in client_tokens)}")

    # Password grant without secret should fail for confidential client
    status, body, raw = http(
        "POST",
        TOKEN_URL,
        {
            "grant_type": "password",
            "client_id": CLIENT_ID,
            "username": "user1",
            "password": "1234",
        },
        form=True,
    )
    save("04b-password-without-secret.json", {"status": status, "body": body})
    log(f"9.4b password without client_secret -> HTTP {status} body={body}")

    # user2 password grant
    status, user2_tokens, raw = http(
        "POST",
        TOKEN_URL,
        {
            "grant_type": "password",
            "client_id": CLIENT_ID,
            "client_secret": secret,
            "username": "user2",
            "password": "1234",
        },
        form=True,
    )
    save("01b-password-grant-user2.json", user2_tokens if isinstance(user2_tokens, dict) else {"status": status, "body": raw})
    log(f"password grant user2 -> HTTP {status}")

    # Part 2 API security tests
    status, body, raw = http("GET", "http://localhost:8087/api/products")
    save("05-products-without-token.json", {"status": status, "body": body})
    log(f"GET /api/products without token -> HTTP {status}")

    status, body, raw = http(
        "GET",
        "http://localhost:8087/api/products",
        headers={"Authorization": f"Bearer {access}"},
    )
    save("05-products-with-token.json", {"status": status, "body": body})
    log(f"GET /api/products with user1 token -> HTTP {status} count={len(body) if isinstance(body, list) else 'n/a'}")

    status, body, raw = http("GET", "http://localhost:8088/api/orders")
    save("06-orders-without-token.json", {"status": status, "body": body})
    log(f"GET /api/orders without token -> HTTP {status}")

    status, orders, raw = http(
        "GET",
        "http://localhost:8088/api/orders",
        headers={"Authorization": f"Bearer {access}"},
    )
    save("06-orders-with-token.json", {"status": status, "body": orders})
    log(f"GET /api/orders with user1 token -> HTTP {status} count={len(orders) if isinstance(orders, list) else 'n/a'}")
    if status == 200 and orders:
        order_id = orders[0]["id"]
        status, order, raw = http(
            "GET",
            f"http://localhost:8088/api/orders/{order_id}",
            headers={"Authorization": f"Bearer {access}"},
        )
        save("06-order-details-with-token.json", {"status": status, "body": order})
        product_name = None
        if isinstance(order, dict) and order.get("productItems"):
            product_name = (order["productItems"][0].get("product") or {}).get("name")
        log(f"GET /api/orders/{{id}} -> HTTP {status} first product name={product_name}")

    # 9.5 Change token parameters
    changed = update_realm_tokens(120, 900, True)
    save("07-token-settings-updated.json", changed)
    log(f"9.5 updated token settings: {changed}")

    status, short_tokens, raw = http(
        "POST",
        TOKEN_URL,
        {
            "grant_type": "password",
            "client_id": CLIENT_ID,
            "client_secret": secret,
            "username": "user1",
            "password": "1234",
        },
        form=True,
    )
    save("07-password-grant-after-ttl-change.json", short_tokens if isinstance(short_tokens, dict) else {"status": status, "body": raw})
    log(f"9.5 password grant after TTL change -> HTTP {status} expires_in={short_tokens.get('expires_in') if isinstance(short_tokens, dict) else None} refresh_expires_in={short_tokens.get('refresh_expires_in') if isinstance(short_tokens, dict) else None}")

    if status == 200:
        old_refresh = short_tokens["refresh_token"]
        status, rotated, raw = http(
            "POST",
            TOKEN_URL,
            {
                "grant_type": "refresh_token",
                "client_id": CLIENT_ID,
                "client_secret": secret,
                "refresh_token": old_refresh,
            },
            form=True,
        )
        save("07-refresh-after-revoke-enabled.json", rotated if isinstance(rotated, dict) else {"status": status, "body": raw})
        log(f"9.5 first refresh after Revoke Refresh Token -> HTTP {status}")
        status, reused, raw = http(
            "POST",
            TOKEN_URL,
            {
                "grant_type": "refresh_token",
                "client_id": CLIENT_ID,
                "client_secret": secret,
                "refresh_token": old_refresh,
            },
            form=True,
        )
        save("07-refresh-reuse-should-fail.json", {"status": status, "body": reused})
        log(f"9.5 reuse of old refresh token -> HTTP {status} body={reused}")

    save("rapport-tests.txt", "\n".join(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
