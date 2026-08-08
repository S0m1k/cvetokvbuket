"""Auth guard on the /v1 admin endpoints (the fix for the public-admin hole)."""

# A representative protected endpoint from each protected router.
PROTECTED_ENDPOINTS = [
    "/api/v1/stores",        # v1_sales
    "/api/v1/workers",       # v1_staff
    "/api/v1/categories",    # v1_catalog
    "/api/v1/warehouses",    # v1_inventory
]


async def test_protected_endpoint_returns_401_without_token(client):
    resp = await client.get("/api/v1/stores")
    assert resp.status_code == 401


async def test_protected_endpoint_returns_200_with_token(client, worker_token):
    resp = await client.get(
        "/api/v1/stores", headers={"Authorization": f"Bearer {worker_token}"}
    )
    assert resp.status_code == 200
    assert "data" in resp.json()


async def test_all_protected_routers_require_auth(client):
    for path in PROTECTED_ENDPOINTS:
        resp = await client.get(path)
        assert resp.status_code == 401, f"{path} should require auth, got {resp.status_code}"


async def test_bearer_token_unlocks_all_protected_routers(client, worker_token):
    headers = {"Authorization": f"Bearer {worker_token}"}
    for path in PROTECTED_ENDPOINTS:
        resp = await client.get(path, headers=headers)
        assert resp.status_code == 200, f"{path} should be reachable with token, got {resp.status_code}"


async def test_invalid_token_is_rejected(client):
    resp = await client.get(
        "/api/v1/stores", headers={"Authorization": "Bearer not-a-real-jwt"}
    )
    assert resp.status_code == 401


async def test_login_with_bad_password_is_401(client, worker_token):
    resp = await client.post(
        "/api/v1/sessions",
        json={"data": {"attributes": {"username": "admin", "password": "wrong"}}},
    )
    assert resp.status_code == 401


async def test_sessions_endpoint_stays_public(client, worker_token):
    """The login endpoint itself must never require a token."""
    resp = await client.post(
        "/api/v1/sessions",
        json={"data": {"attributes": {"username": "admin", "password": "secret123"}}},
    )
    assert resp.status_code == 200


async def test_login_is_case_and_space_insensitive(client):
    """Логин вводят на планшете: клавиатура ставит заглавную первую букву и
    может приклеить пробел — вход не должен от этого падать (боевой случай:
    флорист с кириллическим логином «Ира» не мог войти вовсе)."""
    from app.services.auth import hash_password
    from app.staff_models import Worker
    from tests.conftest import TestingSessionLocal

    async with TestingSessionLocal() as db:
        db.add(
            Worker(
                name="Красникова Ирина",
                login="ира",
                password_hash=hash_password("secret123"),
                status="active",
            )
        )
        await db.commit()

    for typed in ("ира", "Ира", "ИРА", " Ира ", "Ира\n"):
        resp = await client.post(
            "/api/v1/sessions",
            json={
                "data": {
                    "type": "sessions",
                    "attributes": {"username": typed, "password": "secret123"},
                }
            },
        )
        assert resp.status_code == 200, f"логин {typed!r}: {resp.text}"
        assert resp.json()["data"]["attributes"]["accessToken"]

    # Пароль по-прежнему проверяется точно.
    resp = await client.post(
        "/api/v1/sessions",
        json={
            "data": {
                "type": "sessions",
                "attributes": {"username": "Ира", "password": "SECRET123"},
            }
        },
    )
    assert resp.status_code == 401


async def test_parallel_refresh_does_not_kill_session(client):
    """Планшет-касса шлёт несколько запросов сразу: когда access протухает,
    все они продлевают сессию одним refresh-токеном. Раньше побеждал первый,
    остальные получали 401 и кассира выкидывало на вход посреди работы."""
    import asyncio

    from app.services.auth import hash_password
    from app.staff_models import Worker
    from tests.conftest import TestingSessionLocal

    async with TestingSessionLocal() as db:
        db.add(
            Worker(
                name="Кассир",
                login="pos",
                password_hash=hash_password("secret123"),
                status="active",
            )
        )
        await db.commit()

    login = await client.post(
        "/api/v1/sessions",
        json={
            "data": {
                "type": "sessions",
                "attributes": {"username": "pos", "password": "secret123"},
            }
        },
    )
    refresh = login.json()["data"]["attributes"]["refreshToken"]

    async def rotate():
        return await client.post(
            "/api/v1/sessions",
            json={"data": {"type": "sessions", "attributes": {"refreshToken": refresh}}},
        )

    results = await asyncio.gather(*(rotate() for _ in range(5)))
    assert [r.status_code for r in results] == [200] * 5, [r.text for r in results]
    # Каждому выдан рабочий access-токен.
    assert all(r.json()["data"]["attributes"]["accessToken"] for r in results)


async def test_logout_closes_grace_window(client):
    """Явный выход отзывает сессию сразу, не дожидаясь окна отсрочки."""
    from app.services.auth import hash_password
    from app.staff_models import Worker
    from tests.conftest import TestingSessionLocal

    async with TestingSessionLocal() as db:
        db.add(
            Worker(
                name="Кассир",
                login="pos2",
                password_hash=hash_password("secret123"),
                status="active",
            )
        )
        await db.commit()

    login = await client.post(
        "/api/v1/sessions",
        json={
            "data": {
                "type": "sessions",
                "attributes": {"username": "pos2", "password": "secret123"},
            }
        },
    )
    refresh = login.json()["data"]["attributes"]["refreshToken"]

    resp = await client.request(
        "DELETE",
        "/api/v1/sessions",
        json={"data": {"type": "sessions", "attributes": {"refreshToken": refresh}}},
    )
    assert resp.status_code == 204

    resp = await client.post(
        "/api/v1/sessions",
        json={"data": {"type": "sessions", "attributes": {"refreshToken": refresh}}},
    )
    assert resp.status_code == 401
