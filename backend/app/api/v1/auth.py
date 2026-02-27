"""DMS Backend API - Auth Endpoints."""



from fastapi import APIRouter, Depends, Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.api.deps import CurrentUser, DbSession, get_client_ip, get_user_agent
from app.core.rate_limiter import limiter
from app.schemas.auth import (
    LoginRequest,
    PasswordChangeRequest,
    RefreshRequest,
    TokenPair,
    UserProfile,
)
from app.schemas.common import MessageResponse, Meta, SingleResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/login",
    response_model=SingleResponse[TokenPair],
    summary="Login — returns access + refresh tokens",
    status_code=200,
)
@limiter.limit("10/minute")
async def login(
    request: Request,
    body: LoginRequest,
    db: DbSession,
):
    service = AuthService(db)
    access_token, refresh_token, expires_in = await service.login(
        username=body.username,
        password=body.password,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )
    return SingleResponse(
        data=TokenPair(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=expires_in,
        ),
        meta=Meta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Logout — revoke refresh token",
)
async def logout(
    request: Request,
    body: RefreshRequest,
    current_user: CurrentUser,
    db: DbSession,
):
    service = AuthService(db)
    await service.logout(
        refresh_token=body.refresh_token,
        user_id=current_user.id,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )
    return MessageResponse(
        message="Logged out successfully",
        meta=Meta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post(
    "/refresh",
    response_model=SingleResponse[TokenPair],
    summary="Refresh — get new access token",
)
@limiter.limit("20/minute")
async def refresh(
    request: Request,
    body: RefreshRequest,
    db: DbSession,
):
    service = AuthService(db)
    access_token, expires_in = await service.refresh_access_token(
        refresh_token_str=body.refresh_token,
        ip_address=get_client_ip(request),
    )
    return SingleResponse(
        data=TokenPair(
            access_token=access_token,
            refresh_token=body.refresh_token,
            expires_in=expires_in,
        ),
        meta=Meta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get(
    "/me",
    response_model=SingleResponse[UserProfile],
    summary="Get current user profile",
)
async def me(request: Request, current_user: CurrentUser):
    profile = UserProfile(
        id=current_user.id,
        username=current_user.username,
        email=current_user.email,
        full_name=current_user.full_name,
        role_id=current_user.role_id,
        role_name=current_user.role.name if current_user.role else None,
        division_id=current_user.division_id,
        division_name=current_user.division.name if current_user.division else None,
        is_active=current_user.is_active,
        is_superadmin=current_user.role.is_superadmin if current_user.role else False,
        last_login_at=current_user.last_login_at,
        created_at=current_user.created_at,
    )
    return SingleResponse(
        data=profile,
        meta=Meta(request_id=getattr(request.state, "request_id", None)),
    )


@router.put(
    "/me/password",
    response_model=MessageResponse,
    summary="Change own password",
)
@limiter.limit("5/minute")
async def change_password(
    request: Request,
    body: PasswordChangeRequest,
    current_user: CurrentUser,
    db: DbSession,
):
    service = AuthService(db)
    await service.change_password(
        user_id=current_user.id,
        current_password=body.current_password,
        new_password=body.new_password,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )
    return MessageResponse(
        message="Password changed successfully",
        meta=Meta(request_id=getattr(request.state, "request_id", None)),
    )
