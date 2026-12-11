def register_and_login(client, email: str) -> tuple[dict, str]:
    password = "strong-test-password"
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Security Test User",
            "password": password,
        },
    )
    assert registered.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    return registered.json(), login.json()["access_token"]


def test_role_and_ownership_checks_prevent_client_escalation(client) -> None:
    admin_authorization = client.headers["Authorization"]
    admin = client.get("/api/v1/auth/me").json()
    resource_response = client.post(
        "/api/v1/resources",
        json={
            "owner_id": admin["id"],
            "name": "Private Admin Room",
            "resource_type": "meeting_room",
            "hourly_price": "25.00",
        },
    )
    assert resource_response.status_code == 201
    resource_id = resource_response.json()["id"]

    client_user, client_token = register_and_login(
        client, "security-client@example.com"
    )
    client.headers["Authorization"] = f"Bearer {client_token}"

    forbidden_users = client.get("/api/v1/users")
    forbidden_resource = client.post(
        "/api/v1/resources",
        json={
            "owner_id": admin["id"],
            "name": "Unauthorized Room",
            "resource_type": "meeting_room",
            "hourly_price": "10.00",
        },
    )
    own_booking = client.post(
        "/api/v1/bookings",
        json={
            "resource_id": resource_id,
            "client_id": admin["id"],
            "start_at": "2027-03-20T10:00:00",
            "end_at": "2027-03-20T11:00:00",
        },
    )

    assert forbidden_users.status_code == 403
    assert forbidden_resource.status_code == 403
    assert own_booking.status_code == 201
    assert own_booking.json()["client_id"] == client_user["id"]

    client.headers["Authorization"] = admin_authorization
    other_booking = client.post(
        "/api/v1/bookings",
        json={
            "resource_id": resource_id,
            "client_id": admin["id"],
            "start_at": "2027-03-21T10:00:00",
            "end_at": "2027-03-21T11:00:00",
        },
    )
    assert other_booking.status_code == 201
    other_booking_id = other_booking.json()["id"]
    client.headers["Authorization"] = f"Bearer {client_token}"
    assert client.get(f"/api/v1/bookings/{other_booking_id}").status_code == 403


def test_manager_can_only_manage_owned_resources(client) -> None:
    admin_authorization = client.headers["Authorization"]
    manager, manager_token = register_and_login(
        client,
        "security-manager@example.com",
    )
    role_update = client.patch(
        f"/api/v1/users/{manager['id']}/role",
        json={"role": "manager"},
    )
    assert role_update.status_code == 200
    assert role_update.json()["role"] == "manager"

    admin = client.get("/api/v1/auth/me").json()
    foreign_resource = client.post(
        "/api/v1/resources",
        json={
            "owner_id": admin["id"],
            "name": "Admin-Owned Room",
            "resource_type": "meeting_room",
            "hourly_price": "25.00",
        },
    ).json()

    client.headers["Authorization"] = f"Bearer {manager_token}"
    owned_resource = client.post(
        "/api/v1/resources",
        json={
            "owner_id": admin["id"],
            "name": "Manager-Owned Room",
            "resource_type": "meeting_room",
            "hourly_price": "25.00",
        },
    )
    assert owned_resource.status_code == 201
    assert owned_resource.json()["owner"]["id"] == manager["id"]
    denied_update = client.put(
        f"/api/v1/resources/{foreign_resource['id']}",
        json={
            "owner_id": manager["id"],
            "name": "Taken Over Room",
            "resource_type": "meeting_room",
            "description": None,
            "hourly_price": "30.00",
            "is_active": True,
        },
    )
    assert denied_update.status_code == 403
    client.headers["Authorization"] = admin_authorization


def test_security_headers_and_authentication_status_codes(client, monkeypatch) -> None:
    from app.config import settings

    unauthenticated = client.get("/api/v1/users", headers={"Authorization": ""})
    response = client.get("/health")
    cors_preflight = client.options(
        "/health",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    monkeypatch.setattr(settings, "enable_hsts", True)
    https_ready_response = client.get("/health")

    assert unauthenticated.status_code == 401
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "access-control-allow-origin" not in cors_preflight.headers
    assert https_ready_response.headers["strict-transport-security"].startswith(
        "max-age=31536000"
    )
