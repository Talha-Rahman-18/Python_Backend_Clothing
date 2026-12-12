
import os

from fastapi import APIRouter, Response, Cookie, HTTPException

from app.controllers.auth_controller import (
    register_controller,
    login_controller,
    refresh_token_controller,
    logout_controller,
    logout_all_controller
)

from app.schemas.auth_schema import (
    RegisterRequest,
    LoginRequest,
    AuthResponse
)


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


# -----------------------------------------
# COOKIE CONFIGURATION
# -----------------------------------------

COOKIE_SECURE = os.getenv(
    "COOKIE_SECURE", "true"
).lower() == "true"

COOKIE_SAMESITE = os.getenv(
    "COOKIE_SAMESITE", "lax"
).lower()

COOKIE_DOMAIN = os.getenv("COOKIE_DOMAIN") or None

if COOKIE_SAMESITE not in ("lax", "strict", "none"):
    raise RuntimeError("Invalid COOKIE_SAMESITE configuration")

if COOKIE_SAMESITE == "none" and not COOKIE_SECURE:
    raise RuntimeError("SameSite=None requires Secure cookies")


ACCESS_COOKIE_MAX_AGE = 15 * 60
REFRESH_COOKIE_MAX_AGE = 7 * 24 * 60 * 60


# -----------------------------------------
# COOKIE HELPERS
# -----------------------------------------

def set_auth_cookies(
    response: Response,
    access_token: str,
    refresh_token: str
):

    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        max_age=ACCESS_COOKIE_MAX_AGE,
        path="/",
        domain=COOKIE_DOMAIN
    )

    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        max_age=REFRESH_COOKIE_MAX_AGE,
        path="/api/auth",
        domain=COOKIE_DOMAIN
    )


def clear_auth_cookies(response: Response):

    response.delete_cookie(
        key="access_token",
        path="/",
        domain=COOKIE_DOMAIN,
        secure=COOKIE_SECURE,
        httponly=True,
        samesite=COOKIE_SAMESITE
    )

    response.delete_cookie(
        key="refresh_token",
        path="/api/auth",
        domain=COOKIE_DOMAIN,
        secure=COOKIE_SECURE,
        httponly=True,
        samesite=COOKIE_SAMESITE
    )


# -----------------------------------------
# REGISTER
# -----------------------------------------

@router.post("/register", response_model=AuthResponse)
async def register_user(data: RegisterRequest):

    user = await register_controller(data)

    return {
        "message": "Registration successful",
        "user": user
    }


# -----------------------------------------
# LOGIN
# -----------------------------------------

@router.post("/login", response_model=AuthResponse)
async def login_user(
    data: LoginRequest,
    response: Response
):

    result = await login_controller(data)

    set_auth_cookies(
        response,
        result["access_token"],
        result["refresh_token"]
    )

    return {
        "message": "Login successful",
        "user": result["user"]
    }


# -----------------------------------------
# REFRESH TOKEN
# -----------------------------------------

@router.post("/refresh", response_model=AuthResponse)
async def refresh_token(
    response: Response,
    refresh_token: str | None = Cookie(default=None)
):

    print("Received refresh cookie:", bool(refresh_token))

    if not refresh_token:
        raise HTTPException(
            status_code=401,
            detail="Refresh token cookie missing"
        )

    result = await refresh_token_controller(refresh_token)

    set_auth_cookies(
        response,
        result["access_token"],
        result["refresh_token"]
    )

    return {
        "message": "Token refreshed successfully",
        "user": result["user"]
    }


# -----------------------------------------
# LOGOUT CURRENT SESSION
# -----------------------------------------

@router.post("/logout")
async def logout(
    response: Response,
    refresh_token: str | None = Cookie(default=None)
):

    if not refresh_token:
        clear_auth_cookies(response)

        return {"message": "Logged out successfully"}

    result = await logout_controller(refresh_token)

    clear_auth_cookies(response)

    return result


# -----------------------------------------
# LOGOUT ALL DEVICES
# -----------------------------------------

@router.post("/logout-all")
async def logout_all(
    response: Response,
    refresh_token: str | None = Cookie(default=None)
):

    if not refresh_token:
        raise HTTPException(
            status_code=401,
            detail="Refresh token cookie missing"
        )

    result = await logout_all_controller(refresh_token)

    clear_auth_cookies(response)

    return result
