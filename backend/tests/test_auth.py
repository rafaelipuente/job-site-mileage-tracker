import pytest


class TestSignup:
    def test_signup_success(self, client):
        response = client.post(
            "/v1/auth/signup",
            json={"email": "new@example.com", "password": "securepass123", "name": "New User"},
        )
        assert response.status_code == 201
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert "refresh_token" in response.cookies

    def test_signup_duplicate_email(self, client, test_user):
        response = client.post(
            "/v1/auth/signup",
            json={"email": test_user.email, "password": "securepass123", "name": "Duplicate"},
        )
        assert response.status_code == 409
        assert "already registered" in response.json()["detail"]

    def test_signup_invalid_email(self, client):
        response = client.post(
            "/v1/auth/signup",
            json={"email": "not-an-email", "password": "securepass123", "name": "Test"},
        )
        assert response.status_code == 422

    def test_signup_short_password(self, client):
        response = client.post(
            "/v1/auth/signup",
            json={"email": "test@example.com", "password": "short", "name": "Test"},
        )
        assert response.status_code == 422


class TestLogin:
    def test_login_success(self, client, test_user):
        response = client.post(
            "/v1/auth/login",
            json={"email": test_user.email, "password": "testpassword123"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in response.cookies

    def test_login_wrong_password(self, client, test_user):
        response = client.post(
            "/v1/auth/login",
            json={"email": test_user.email, "password": "wrongpassword"},
        )
        assert response.status_code == 401
        assert "Invalid email or password" in response.json()["detail"]

    def test_login_nonexistent_user(self, client):
        response = client.post(
            "/v1/auth/login",
            json={"email": "nonexistent@example.com", "password": "anypassword"},
        )
        assert response.status_code == 401

    def test_login_rate_limit(self, client, test_user):
        for i in range(6):
            response = client.post(
                "/v1/auth/login",
                json={"email": test_user.email, "password": "wrongpassword"},
            )
            if i < 5:
                assert response.status_code == 401
            else:
                assert response.status_code == 429
                assert "Too many login attempts" in response.json()["detail"]


class TestRefresh:
    def test_refresh_success(self, client, test_user):
        login_response = client.post(
            "/v1/auth/login",
            json={"email": test_user.email, "password": "testpassword123"},
        )
        assert login_response.status_code == 200

        refresh_token = login_response.cookies.get("refresh_token")
        refresh_response = client.post(
            "/v1/auth/refresh", cookies={"refresh_token": refresh_token}
        )
        assert refresh_response.status_code == 200
        assert "access_token" in refresh_response.json()

    def test_refresh_no_cookie(self, client):
        response = client.post("/v1/auth/refresh")
        assert response.status_code == 401


class TestLogout:
    def test_logout(self, client, test_user):
        login_response = client.post(
            "/v1/auth/login",
            json={"email": test_user.email, "password": "testpassword123"},
        )
        assert login_response.status_code == 200

        logout_response = client.post("/v1/auth/logout")
        assert logout_response.status_code == 200
        assert logout_response.json()["message"] == "Logged out successfully"


class TestMe:
    def test_me_authenticated(self, client, test_user, auth_headers):
        response = client.get("/v1/auth/me", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == test_user.email
        assert data["name"] == test_user.name

    def test_me_unauthenticated(self, client):
        response = client.get("/v1/auth/me")
        assert response.status_code == 401
