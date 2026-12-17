"""Google ID-token verification and revocable, database-backed cookie sessions.

Only Google-verified profile fields are accepted. Google tokens are never stored.
Session and login nonce values are stored hashed, not as usable credentials.
"""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
import secrets
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from backend.schemas.common import SuccessResponse

router = APIRouter(prefix="/auth", tags=["authentication"])
SESSION_COOKIE = "claimwise_session"
NONCE_COOKIE = "claimwise_login_nonce"


def now():
    return datetime.now(timezone.utc)


def digest(value: str) -> str:
    return sha256(value.encode()).hexdigest()


def check_origin(request: Request, *, required: bool = False):
    origin = request.headers.get("origin")
    if (required and not origin) or (
        origin and origin not in request.app.state.settings.cors_origins
    ):
        raise HTTPException(403, "Request origin is not allowed.")


def optional_user(request: Request) -> dict | None:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    # Protect cookie-authenticated writes, including multipart claim submission.
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        check_origin(request, required=True)
    with request.app.state.claim_repository.connection() as conn:
        row = conn.execute(
            "SELECT u.user_id, u.name, u.email, u.profile_picture_url, u.created_at "
            "FROM users u JOIN auth_sessions s ON s.user_id = u.user_id "
            "WHERE s.token_hash = ? AND s.expires_at > ?",
            (digest(token), now().isoformat()),
        ).fetchone()
    return dict(row) if row else None


def require_user(user=Depends(optional_user)):
    if user is None:
        raise HTTPException(401, "Please sign in.")
    return user


def authorize_claim(request: Request, claim_id: str):
    user = optional_user(request)
    with request.app.state.claim_repository.connection() as conn:
        row = conn.execute("SELECT user_id FROM claims WHERE claim_id = ?", (claim_id,)).fetchone()
    # Preserve existing anonymous claims, but never expose owned claims to others.
    if row is None or (row["user_id"] and (user is None or row["user_id"] != user["user_id"])):
        raise HTTPException(404, "Claim was not found.")


def cookie(response: Response, request: Request, key: str, value: str, max_age: int):
    response.set_cookie(
        key, value, max_age=max_age, httponly=True, samesite="lax",
        secure=request.app.state.settings.session_cookie_secure, path="/",
    )


@router.get("/config")
def config(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return SuccessResponse(data={"google_client_id": request.app.state.settings.google_client_id})


@router.post("/nonce")
def login_nonce(request: Request, response: Response):
    check_origin(request, required=True)
    if not request.app.state.settings.google_client_id:
        raise HTTPException(503, "Google sign-in has not been configured.")
    nonce = secrets.token_urlsafe(32)
    with request.app.state.claim_repository.connection() as conn:
        conn.execute("DELETE FROM auth_nonces WHERE expires_at <= ?", (now().isoformat(),))
        conn.execute("INSERT INTO auth_nonces VALUES (?, ?)",
                     (digest(nonce), (now() + timedelta(minutes=10)).isoformat()))
    cookie(response, request, NONCE_COOKIE, nonce, 600)
    response.headers["Cache-Control"] = "no-store"
    return SuccessResponse(data={"nonce": nonce})


class GoogleLogin(BaseModel):
    credential: str = Field(min_length=1, max_length=16384)


def verify_google_token(credential: str, audience: str):
    from google.auth.transport.requests import Request as GoogleRequest
    from google.oauth2 import id_token

    # Verifies Google's signature, issuer, expiry, and this application's audience.
    return id_token.verify_oauth2_token(credential, GoogleRequest(), audience)


@router.post("/google")
def google_login(payload: GoogleLogin, request: Request, response: Response):
    check_origin(request, required=True)
    audience = request.app.state.settings.google_client_id
    if not audience:
        raise HTTPException(503, "Google sign-in has not been configured.")
    nonce = request.cookies.get(NONCE_COOKIE, "")
    if not nonce:
        raise HTTPException(401, "Restart Google sign-in.")
    try:
        info = verify_google_token(payload.credential, audience)
    except ValueError:
        raise HTTPException(401, "Google sign-in could not be verified.") from None
    except Exception:
        # Do not log the credential or the verifier exception, which may contain it.
        raise HTTPException(503, "Google verification is temporarily unavailable.") from None
    if (not info.get("sub") or info.get("email_verified") is not True
            or not info.get("email") or not secrets.compare_digest(str(info.get("nonce", "")), nonce)):
        raise HTTPException(401, "Google sign-in could not be verified.")
    timestamp = now()
    token = secrets.token_urlsafe(32)
    picture = info.get("picture") or None
    if picture and not picture.startswith("https://"):
        picture = None
    with request.app.state.claim_repository.connection() as conn:
        consumed = conn.execute(
            "DELETE FROM auth_nonces WHERE nonce_hash = ? AND expires_at > ?",
            (digest(nonce), timestamp.isoformat()),
        )
        if consumed.rowcount != 1:
            raise HTTPException(401, "Sign-in expired. Please try again.")
        conn.execute(
            "INSERT INTO users VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(google_id) DO UPDATE SET "
            "name = excluded.name, email = excluded.email, profile_picture_url = excluded.profile_picture_url",
            (str(uuid4()), info["sub"], info.get("name") or "", info["email"], picture, timestamp.isoformat()),
        )
        user = dict(conn.execute(
            "SELECT user_id, name, email, profile_picture_url, created_at FROM users WHERE google_id = ?",
            (info["sub"],),
        ).fetchone())
        old_token = request.cookies.get(SESSION_COOKIE)
        if old_token:
            conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (digest(old_token),))
        conn.execute("DELETE FROM auth_sessions WHERE expires_at <= ?", (timestamp.isoformat(),))
        conn.execute("INSERT INTO auth_sessions VALUES (?, ?, ?)",
                     (digest(token), user["user_id"],
                      (timestamp + timedelta(days=request.app.state.settings.session_days)).isoformat()))
    cookie(response, request, SESSION_COOKIE, token, request.app.state.settings.session_days * 86400)
    response.delete_cookie(NONCE_COOKIE, path="/")
    response.headers["Cache-Control"] = "no-store"
    return SuccessResponse(data=user)


@router.get("/me")
def me(response: Response, user=Depends(optional_user)):
    response.headers["Cache-Control"] = "no-store"
    return SuccessResponse(data=user)


@router.post("/logout")
def logout(request: Request, response: Response):
    check_origin(request, required=True)
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        with request.app.state.claim_repository.connection() as conn:
            conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (digest(token),))
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(NONCE_COOKIE, path="/")
    response.headers["Cache-Control"] = "no-store"
    return SuccessResponse(data={"logged_out": True})
