"""Pure frozen domain value objects for the ``zalo`` module."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class _FrozenModel(BaseModel):
    model_config = ConfigDict(frozen=True)


class ZaloProfile(_FrozenModel):
    """Profile snapshot returned by Zalo Graph API."""

    id: str
    name: str = ""


class ZaloOAuthState(_FrozenModel):
    """PKCE login state for Zalo OAuth."""

    code_verifier: str
    code_challenge: str
    login_url: str


__all__ = ["ZaloOAuthState", "ZaloProfile"]
