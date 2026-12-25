from tests.test_chats import client  # noqa: F401  (a fixture)

ADA = {
    "first_name": "Ada", "last_name": "L", "username": "ada",
    "email": "ada@example.com", "hashed_password": "password123", "created_at": "2026-01-01",
}


def test_taken_username_or_email_is_refused(client):  # noqa: F811
    assert client.post("/users/register", json=ADA).status_code == 201
    for change in ({"username": "ada2"}, {"email": "new@example.com"}):
        res = client.post("/users/register", json={**ADA, **change})
        assert (res.status_code, res.json()["detail"]) == (409, "That username or email is already taken.")
    assert client.post("/users/login", json={"username": "ada", "password": "password123"}).json()["access_token"]
