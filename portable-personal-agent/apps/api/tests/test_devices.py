def _auth_headers(client, email="devices@example.com", password="supersecret123"):
    client.post("/api/v1/auth/register", json={"email": email, "password": password})
    login_resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    token = login_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_register_list_and_delete_device(client):
    headers = _auth_headers(client)

    create_resp = client.post(
        "/api/v1/devices",
        json={"name": "Work Laptop", "kind": "laptop", "operating_system": "macOS"},
        headers=headers,
    )
    assert create_resp.status_code == 201
    device_id = create_resp.json()["id"]

    list_resp = client.get("/api/v1/devices", headers=headers)
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    delete_resp = client.delete(f"/api/v1/devices/{device_id}", headers=headers)
    assert delete_resp.status_code == 204

    list_resp_after = client.get("/api/v1/devices", headers=headers)
    assert list_resp_after.json() == []


def test_devices_require_auth(client):
    resp = client.get("/api/v1/devices")
    assert resp.status_code == 401


def test_register_device_rejects_unknown_kind(client):
    headers = _auth_headers(client, email="invalid-kind@example.com")
    resp = client.post(
        "/api/v1/devices",
        json={"name": "Mystery", "kind": "toaster"},
        headers=headers,
    )
    assert resp.status_code == 422


def test_user_cannot_delete_another_users_device(client):
    owner_headers = _auth_headers(client, email="owner@example.com")
    create_resp = client.post(
        "/api/v1/devices",
        json={"name": "Owner Laptop", "kind": "laptop", "operating_system": "Windows"},
        headers=owner_headers,
    )
    assert create_resp.status_code == 201
    device_id = create_resp.json()["id"]

    other_headers = _auth_headers(client, email="other@example.com")
    delete_resp = client.delete(f"/api/v1/devices/{device_id}", headers=other_headers)
    assert delete_resp.status_code == 404

    owner_list = client.get("/api/v1/devices", headers=owner_headers)
    assert owner_list.status_code == 200
    assert [device["id"] for device in owner_list.json()] == [device_id]
