from sqlalchemy import event


def create_user(client, email: str = "manager@example.com") -> dict:
    response = client.post(
        "/api/v1/users",
        json={"email": email, "full_name": "Resource Manager"},
    )
    assert response.status_code == 201
    return response.json()


def create_resource(
    client,
    owner_id: int,
    name: str,
    price: str,
    resource_type: str = "meeting_room",
) -> dict:
    response = client.post(
        "/api/v1/resources",
        json={
            "owner_id": owner_id,
            "name": name,
            "resource_type": resource_type,
            "description": "A bookable meeting room",
            "hourly_price": price,
        },
    )
    assert response.status_code == 201
    return response.json()


def test_resource_crud(client) -> None:
    owner = create_user(client)
    resource = create_resource(client, owner["id"], "North Room", "35.00")
    resource_id = resource["id"]

    assert resource["owner"]["id"] == owner["id"]
    assert resource["bookings"] == []

    response = client.get(f"/api/v1/resources/{resource_id}")
    assert response.status_code == 200
    assert response.json()["name"] == "North Room"

    response = client.put(
        f"/api/v1/resources/{resource_id}",
        json={
            "owner_id": owner["id"],
            "name": "North Room Updated",
            "resource_type": "meeting_room",
            "description": None,
            "hourly_price": "40.00",
            "is_active": True,
        },
    )
    assert response.status_code == 200
    assert response.json()["hourly_price"] == "40.00"

    client.delete(f"/api/v1/resources/{resource_id}")
    response = client.get(f"/api/v1/resources/{resource_id}")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")


def test_booking_crud_and_nested_relationships(client) -> None:
    owner = create_user(client, "owner@example.com")
    customer = create_user(client, "customer@example.com")
    resource = create_resource(client, owner["id"], "Meeting Room", "30.00")
    booking_data = {
        "resource_id": resource["id"],
        "client_id": customer["id"],
        "start_at": "2026-12-20T10:00:00",
        "end_at": "2026-12-20T11:00:00",
    }

    response = client.post("/api/v1/bookings", json=booking_data)
    assert response.status_code == 201
    booking = response.json()
    booking_id = booking["id"]
    assert booking["resource"]["id"] == resource["id"]
    assert booking["client"]["id"] == customer["id"]

    second_booking = client.post(
        "/api/v1/bookings",
        json={
            **booking_data,
            "start_at": "2026-12-21T10:00:00",
            "end_at": "2026-12-21T11:00:00",
        },
    )
    assert second_booking.status_code == 201

    resource_response = client.get(f"/api/v1/resources/{resource['id']}")
    assert len(resource_response.json()["bookings"]) == 2
    assert all(
        item["client"]["id"] == customer["id"]
        for item in resource_response.json()["bookings"]
    )

    response = client.get(
        f"/api/v1/bookings?resource_id={resource['id']}&status=pending"
        "&sort_by=start_at&sort_order=desc&limit=1"
    )
    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert response.json()["items"][0]["id"] == second_booking.json()["id"]

    response = client.delete(f"/api/v1/resources/{resource['id']}")
    assert response.status_code == 409
    assert response.headers["content-type"].startswith("application/problem+json")

    booking_data["status"] = "confirmed"
    response = client.put(f"/api/v1/bookings/{booking_id}", json=booking_data)
    assert response.status_code == 200
    assert response.json()["status"] == "confirmed"

    response = client.get(f"/api/v1/bookings/{booking_id}")
    assert response.status_code == 200
    assert response.json()["resource"]["name"] == "Meeting Room"

    response = client.delete(f"/api/v1/bookings/{booking_id}")
    assert response.status_code == 204


def test_resource_filters_sorting_pagination_and_validation(client) -> None:
    owner = create_user(client)
    create_resource(client, owner["id"], "Small Room", "20.00")
    create_resource(client, owner["id"], "Large Room", "50.00")
    create_resource(client, owner["id"], "Desk", "15.00", resource_type="desk")

    response = client.get(
        "/api/v1/resources?resource_type=meeting_room&min_price=20"
        "&sort_by=hourly_price&sort_order=desc&limit=1&offset=0"
    )
    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert response.json()["items"][0]["name"] == "Large Room"
    assert response.json()["limit"] == 1

    response = client.get("/api/v1/resources?min_price=40&max_price=10")
    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/problem+json")

    response = client.post(
        "/api/v1/resources",
        json={
            "owner_id": owner["id"],
            "name": "Invalid Price",
            "resource_type": "room",
            "hourly_price": -1,
        },
    )
    assert response.status_code == 422
    assert response.json()["type"] == "about:blank"
    assert "errors" in response.json()

    response = client.post(
        "/api/v1/users",
        json={
            "email": "unsafe@example.com",
            "full_name": "Unsafe Role",
            "role": "admin",
        },
    )
    assert response.status_code == 422


def test_resource_list_eager_loads_relationships(client, db_engine) -> None:
    owner = create_user(client)
    customer = create_user(client, "client@example.com")
    resources = [
        create_resource(client, owner["id"], f"Room {number}", "25.00")
        for number in range(3)
    ]
    for number, resource in enumerate(resources):
        client.post(
            "/api/v1/bookings",
            json={
                "resource_id": resource["id"],
                "client_id": customer["id"],
                "start_at": f"2026-12-2{number + 1}T10:00:00",
                "end_at": f"2026-12-2{number + 1}T11:00:00",
            },
        )

    statements: list[str] = []

    def count_selects(_conn, _cursor, statement, _parameters, _context, _executemany):
        if statement.lstrip().lower().startswith("select"):
            statements.append(statement)

    event.listen(db_engine, "before_cursor_execute", count_selects)
    try:
        response = client.get("/api/v1/resources?limit=100")
    finally:
        event.remove(db_engine, "before_cursor_execute", count_selects)

    assert response.status_code == 200
    assert len(response.json()["items"]) == 3
    assert len(statements) <= 6


def test_missing_references_and_duplicate_email_use_problem_details(client) -> None:
    create_user(client)
    duplicate = client.post(
        "/api/v1/users",
        json={"email": "manager@example.com", "full_name": "Duplicate"},
    )
    assert duplicate.status_code == 409
    assert duplicate.headers["content-type"].startswith("application/problem+json")

    missing_owner = client.post(
        "/api/v1/resources",
        json={
            "owner_id": 999,
            "name": "Orphan",
            "resource_type": "room",
            "hourly_price": "10.00",
        },
    )
    assert missing_owner.status_code == 404
    assert missing_owner.json()["title"] == "Not Found"
