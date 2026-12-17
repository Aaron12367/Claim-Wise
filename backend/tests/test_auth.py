"""Auth integration tests use a mocked Google verifier, never fake live logins."""

from datetime import datetime, timedelta, timezone
import sqlite3

import pytest
from fastapi.testclient import TestClient

from backend.api.routes import auth
from backend.core.config import Settings
from backend.main import create_app

ORIGIN = {"Origin": "http://localhost:5173"}
PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n%%EOF\n"


@pytest.fixture
def settings(tmp_path):
    return Settings(
        environment="test", database_path=str(tmp_path / "claims.db"),
        uploads_dir=str(tmp_path / "uploads"), google_client_id="test-client-id",
    )


def login(client, monkeypatch, subject="test-google-subject"):
    response = client.post("/api/v1/auth/nonce", headers=ORIGIN)
    assert response.status_code == 200
    nonce = response.json()["data"]["nonce"]
    def verifier(credential, audience):
        assert credential == "test-only-credential"
        assert audience == "test-client-id"
        return {
            "sub": subject, "email_verified": True, "email": "person@example.test",
            "name": "Test Person", "picture": "https://lh3.googleusercontent.com/test-photo",
            "nonce": nonce,
        }
    monkeypatch.setattr(auth, "verify_google_token", verifier)
    result = client.post("/api/v1/auth/google", headers=ORIGIN,
                         json={"credential": "test-only-credential"})
    assert result.status_code == 200, result.text
    return result.json()["data"]


def submit(client):
    return client.post("/api/v1/claims", headers=ORIGIN,
                       data={"claim_amount": "100", "diagnosis_code": "A01", "policy_id": "POL-TEST"},
                       files={"supporting_documents": ("test.pdf", PDF, "application/pdf")})


def test_login_claim_link_restart_isolation_and_logout(settings, monkeypatch):
    app = create_app(settings)
    with TestClient(app) as client, TestClient(app) as other:
        user = login(client, monkeypatch)
        cookie = client.cookies.get(auth.SESSION_COOKIE)
        assert cookie
        assert client.get("/api/v1/auth/me").json()["data"]["name"] == "Test Person"
        response = submit(client)
        assert response.status_code == 201
        claim_id = response.json()["data"]["claim_id"]
        result = client.post(f"/api/v1/claims/{claim_id}/assessment", headers=ORIGIN, json={})
        assert result.status_code == 200, result.text
        assert len(client.get("/api/v1/claims/mine").json()["data"]) == 1
        assert other.get("/api/v1/claims/mine").status_code == 401
        login(other, monkeypatch, "another-google-subject")
        assert other.get("/api/v1/claims/mine").json()["data"] == []
        for method, path, body in [
            ("post", "assessment", {}),
            ("get", "reviews", None),
            ("post", "reviews", {"reviewer_action": "CONFIRM", "reviewer_verdict": "INSUFFICIENT_INFO"}),
        ]:
            kwargs = {"json": body} if body is not None else {}
            assert getattr(other, method)(f"/api/v1/claims/{claim_id}/{path}",
                                          headers=ORIGIN, **kwargs).status_code == 404
        # Foreign-origin writes cannot use an authenticated cookie.
        assert client.post("/api/v1/claims", headers={"Origin": "https://evil.example"},
                           data={"claim_amount": "100", "diagnosis_code": "A01", "policy_id": "POL-TEST"},
                           files={"supporting_documents": ("test.pdf", PDF, "application/pdf")}).status_code == 403
    with TestClient(create_app(settings)) as restarted:
        restarted.cookies.set(auth.SESSION_COOKIE, cookie)
        assert restarted.get("/api/v1/auth/me").json()["data"]["user_id"] == user["user_id"]
        assert len(restarted.get("/api/v1/claims/mine").json()["data"]) == 1
        assert restarted.post("/api/v1/auth/logout", headers=ORIGIN).status_code == 200
        restarted.cookies.set(auth.SESSION_COOKIE, cookie)
        assert restarted.get("/api/v1/auth/me").json()["data"] is None
    with sqlite3.connect(settings.database_path) as conn:
        assert conn.execute("SELECT user_id FROM claims WHERE claim_id = ?", (claim_id,)).fetchone()[0] == user["user_id"]
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert conn.execute("SELECT token_hash FROM auth_sessions WHERE token_hash = ?", (cookie,)).fetchone() is None
        assert "test-only-credential" not in "\n".join(conn.iterdump())


@pytest.mark.parametrize("issue", ["bad_token", "wrong_nonce", "unverified_email", "expired_nonce"])
def test_invalid_login_rejected(settings, monkeypatch, issue):
    with TestClient(create_app(settings)) as client:
        nonce = client.post("/api/v1/auth/nonce", headers=ORIGIN).json()["data"]["nonce"]
        def verifier(*_):
            if issue == "bad_token":
                raise ValueError("bad signature / audience / expired token")
            return {"sub": "test", "email": "person@example.test",
                    "email_verified": issue != "unverified_email",
                    "nonce": "wrong" if issue == "wrong_nonce" else nonce}
        monkeypatch.setattr(auth, "verify_google_token", verifier)
        if issue == "expired_nonce":
            with sqlite3.connect(settings.database_path) as conn:
                conn.execute("UPDATE auth_nonces SET expires_at = ?",
                             ((datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(),))
        result = client.post("/api/v1/auth/google", headers=ORIGIN, json={"credential": "invalid"})
        assert result.status_code == 401
        assert client.get("/api/v1/auth/me").json()["data"] is None
        with sqlite3.connect(settings.database_path) as conn:
            assert conn.execute("SELECT count(*) FROM users").fetchone()[0] == 0


def test_repeat_login_upserts_user_and_nonce_cannot_replay(settings, monkeypatch):
    with TestClient(create_app(settings)) as client:
        original = login(client, monkeypatch)
        # Reinstating a consumed nonce cannot mint a second session.
        nonce = client.post("/api/v1/auth/nonce", headers=ORIGIN).json()["data"]["nonce"]
        monkeypatch.setattr(auth, "verify_google_token", lambda *_: {
            "sub": "test-google-subject", "email_verified": True, "email": "changed@example.test",
            "name": "Updated Name", "nonce": nonce,
        })
        result = client.post("/api/v1/auth/google", headers=ORIGIN, json={"credential": "test"})
        assert result.json()["data"]["user_id"] == original["user_id"]
        assert result.json()["data"]["name"] == "Updated Name"
        assert "HttpOnly" in result.headers["set-cookie"]
        client.cookies.set(auth.NONCE_COOKIE, nonce)
        assert client.post("/api/v1/auth/google", headers=ORIGIN, json={"credential": "test"}).status_code == 401
        with sqlite3.connect(settings.database_path) as conn:
            assert conn.execute("SELECT count(*) FROM users").fetchone()[0] == 1


def test_auth_unconfigured_does_not_block_guest(settings):
    settings.google_client_id = ""
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/v1/auth/me").json()["data"] is None
        assert client.post("/api/v1/auth/nonce", headers=ORIGIN).status_code == 503
        assert submit(client).status_code == 201
        with sqlite3.connect(settings.database_path) as conn:
            assert conn.execute("SELECT user_id FROM claims").fetchone()[0] is None


def test_expired_and_tampered_sessions_are_not_authenticated(settings, monkeypatch):
    with TestClient(create_app(settings)) as client:
        login(client, monkeypatch)
        token = client.cookies.get(auth.SESSION_COOKIE)
        with sqlite3.connect(settings.database_path) as conn:
            conn.execute("UPDATE auth_sessions SET expires_at = ?",
                         ((datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat(),))
        assert client.get("/api/v1/auth/me").json()["data"] is None
        assert client.get("/api/v1/claims/mine").status_code == 401
        client.cookies.clear()
        client.cookies.set(auth.SESSION_COOKIE, token + "tampered")
        assert client.get("/api/v1/auth/me").json()["data"] is None


def test_migration_preserves_anonymous_claims(settings):
    from backend.repositories.sqlite_store import SCHEMA
    # Simulate the schema before ownership was introduced.
    with sqlite3.connect(settings.database_path) as conn:
        conn.executescript(SCHEMA.replace(",\n    user_id TEXT REFERENCES users(user_id)", ""))
        conn.execute(
            "INSERT INTO claims (claim_id, submitted_at, status, claim_payload_json) VALUES (?, ?, ?, ?)",
            ("claim-legacy", datetime.now(timezone.utc).isoformat(), "RECEIVED", "{}"),
        )
    app = create_app(settings)
    with app.state.claim_repository.connection() as conn:
        assert conn.execute("SELECT user_id FROM claims WHERE claim_id = 'claim-legacy'").fetchone()[0] is None
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
