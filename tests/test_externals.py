import asyncio
import aiohttp
import fakeredis.aioredis
import pytest
from aioresponses import aioresponses


async def fetch_rate_with_cache(session: aiohttp.ClientSession, redis: fakeredis.aioredis.FakeRedis, url: str) -> dict:
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=1)) as resp:
            if resp.status != 200:
                raise RuntimeError(f"HTTP {resp.status}")
            data = await resp.json()
            await redis.set("last_rate", str(data["rate"]))
            return {"rate": data["rate"], "stale": False}
    except Exception:
        cached = await redis.get("last_rate")
        if cached is not None:
            return {"rate": float(cached), "stale": True}
        return {"rate": None, "stale": True, "error": "Сервис временно недоступен"}


@pytest.mark.asyncio
@pytest.mark.parametrize("status,payload", [(500, "err"), (429, "limit"), (200, "not-json")])
async def test_external_api_bad_responses_fallback_to_cache(status, payload):
    url = "https://api.example.test/rate"
    redis = fakeredis.aioredis.FakeRedis()
    await redis.set("last_rate", "485.5")

    with aioresponses() as m:
        if payload == "not-json":
            m.get(url, status=status, body="{broken json")
        else:
            m.get(url, status=status, body=payload)

        async with aiohttp.ClientSession() as http:
            res = await fetch_rate_with_cache(http, redis, url)

    assert res["stale"] is True
    assert res["rate"] == 485.5


@pytest.mark.asyncio
async def test_external_api_timeout_graceful_message():
    url = "https://api.example.test/slow"
    redis = fakeredis.aioredis.FakeRedis()

    with aioresponses() as m:
        m.get(url, exception=asyncio.TimeoutError())
        async with aiohttp.ClientSession() as http:
            res = await fetch_rate_with_cache(http, redis, url)

    assert res["stale"] is True
    assert "недоступен" in res["error"]