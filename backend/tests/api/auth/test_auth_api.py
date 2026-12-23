"""
API Tests for Auth Controller (/api/v1/auth).
Focus on /auth/me endpoint and environment-aware cookie handling.
"""

from fastapi import Response

from app.auth.controller import _clear_auth_cookies, _set_auth_cookies
from app.core.config import settings


def test_get_me_success(admin_client):
    """Khi user đăng nhập, GET /auth/me query CSDL và trả về đầy đủ UserReponseMe."""
    res = admin_client.get("/api/v1/auth/me")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True
    user_data = data["data"]
    assert user_data["id"] is not None
    assert "name" in user_data
    assert "email" in user_data
    assert "status" in user_data
    assert "is_deleted" in user_data
    assert "role_names" in user_data
    assert "permissions" in user_data


def test_get_me_unauthenticated(unauth_client):
    """Chưa đăng nhập gọi /auth/me phải trả về 401."""
    res = unauth_client.get("/api/v1/auth/me")
    assert res.status_code == 401


def test_set_auth_cookies_local_uses_host_only_without_secure(monkeypatch):
    """Môi trường local/dev chỉ set host-only cookie, không gắn Domain prod hay Secure."""
    monkeypatch.setattr(settings, "ENVIRONMENT", "local")
    monkeypatch.setattr(settings, "COOKIE_DOMAIN", ".dutai.io.vn")
    monkeypatch.setattr(settings, "COOKIE_SECURE", None)

    response = Response()
    _set_auth_cookies(response, "access-jwt", "refresh-jwt")

    set_cookies = response.headers.getlist("set-cookie")
    assert len(set_cookies) == 2
    for header in set_cookies:
        lower = header.lower()
        assert "domain=" not in lower
        assert "secure;" not in lower and not lower.endswith("secure")
        assert "httponly" in lower


def test_set_and_clear_auth_cookies_production_clears_legacy_host_only(monkeypatch):
    """Môi trường production xóa host-only cookie cũ khi set domain cookie và xóa cả hai khi logout."""
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "COOKIE_DOMAIN", ".dutai.io.vn")
    monkeypatch.setattr(settings, "COOKIE_SECURE", None)

    login_response = Response()
    _set_auth_cookies(login_response, "access-jwt", "refresh-jwt")
    login_headers = login_response.headers.getlist("set-cookie")
    assert len(login_headers) == 4
    assert any("access_token=\"\";" in h and "domain=" not in h.lower() for h in login_headers)
    assert any("access_token=access-jwt" in h and "domain=.dutai.io.vn" in h.lower() and "secure" in h.lower() for h in login_headers)

    logout_response = Response()
    _clear_auth_cookies(logout_response)
    logout_headers = logout_response.headers.getlist("set-cookie")
    assert len(logout_headers) == 4
    assert any("access_token=\"\";" in h and "domain=" not in h.lower() for h in logout_headers)
    assert any("access_token=\"\";" in h and "domain=.dutai.io.vn" in h.lower() for h in logout_headers)


def test_logout_endpoint_returns_success(unauth_client):
    """POST /api/v1/auth/logout trả 200 và phát Set-Cookie xóa access_token & refresh_token."""
    res = unauth_client.post("/api/v1/auth/logout")
    assert res.status_code == 200
    assert res.json()["is_success"] is True
    set_cookies = res.headers.get_list("set-cookie")
    assert any(h.startswith("access_token=") for h in set_cookies)
    assert any(h.startswith("refresh_token=") for h in set_cookies)
