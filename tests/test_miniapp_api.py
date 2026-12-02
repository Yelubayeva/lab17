import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

import pytest
from aiohttp import web

TEST_BOT_TOKEN = "9176053197:AAHL3QgGAK--CLxQoJBzbl17nYgvAbiVl94"


def build_init_data(user_id: int = 999, bot_token: str = TEST_BOT_TOKEN, auth_date: int | None = None) -> str:
    if auth_date is None:
        auth_date = int(time.time())
    payload = {
        "auth_date": str(auth_date),
        "user": json.dumps({"id": user_id, "first_name": "MiniUser"}, separators=(",", ":")),
    }
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(payload.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    sig = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    payload["hash"] = sig
    return urlencode(payload)


def verify_init_data(init_data: str, bot_token: str = TEST_BOT_TOKEN) -> dict | None:
    if not init_data:
        return None
    pairs = dict(item.split("=", 1) for item in init_data.split("&") if "=" in item)
    received_hash = pairs.pop("hash", None)
    if not received_hash:
        return None
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_hash, received_hash):
        return None
    return json.loads(pairs["user"])


def create_app() -> web.Application:
    app = web.Application()
    app["scores"] = {}
    app["last_tap"] = {}

    async def tap_handler(request: web.Request) -> web.Response:
        raw_init = request.headers.get("X-Init-Data", "")
        user = verify_init_data(raw_init)
        if not user:
            return web.json_response({"error": "unauthorized"}, status=401)

        body = await request.json()
        count = int(body.get("count", 1))
        if count <= 0 or count > 20:
            return web.json_response({"error": "invalid count"}, status=400)

        uid = user["id"]
        now = float(body.get("now", 1000.0))
        if now - app["last_tap"].get(uid, -9999.0) < 1.0:
            return web.json_response({"error": "cooldown"}, status=429)

        app["last_tap"][uid] = now
        app["scores"][uid] = app["scores"].get(uid, 0) + count
        return web.json_response({"score": app["scores"][uid]})

    app.router.add_post("/api/tap", tap_handler)
    return app


@pytest.fixture
def valid_init_data() -> str:
    return build_init_data(user_id=777, auth_date=1700000000)


@pytest.mark.asyncio
async def test_api_rejects_missing_and_forged_init_data(aiohttp_client):
    client = await aiohttp_client(create_app())

    r_missing = await client.post("/api/tap", json={"count": 1})
    assert r_missing.status == 401

    forged = build_init_data(user_id=777, bot_token="999999:FAKE_TOKEN", auth_date=1700000000)
    r_forged = await client.post("/api/tap", headers={"X-Init-Data": forged}, json={"count": 1})
    assert r_forged.status == 401


@pytest.mark.asyncio
async def test_api_tap_flow_and_anti_cheat(aiohttp_client, valid_init_data):
    client = await aiohttp_client(create_app())
    headers = {"X-Init-Data": valid_init_data}

    # Корректный тап
    ok = await client.post("/api/tap", headers=headers, json={"count": 5, "now": 100.0})
    assert ok.status == 200
    assert (await ok.json())["score"] == 5

    # Повтор в кулдаун (< 1.0 сек)
    cd = await client.post("/api/tap", headers=headers, json={"count": 1, "now": 100.2})
    assert cd.status == 429

    # Накрутка count=100000
    cheat = await client.post("/api/tap", headers=headers, json={"count": 100000, "now": 105.0})
    assert cheat.status == 400