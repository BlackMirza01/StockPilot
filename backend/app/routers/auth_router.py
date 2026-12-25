from fastapi import APIRouter, HTTPException, Request, status

from app.auth import create_access_token, verify_password
from app.config import get_settings
from app.deps import CurrentUser, DbDep
from app.models import User
from app.ratelimit import AttemptLimiter
from app.schemas import LoginRequest, TokenResponse, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])

_settings = get_settings()
_login_limiter = AttemptLimiter(_settings.login_max_failures, _settings.login_window_seconds)


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, db: DbDep):
    client_ip = request.client.host if request.client else "unknown"
    throttle_key = f"{client_ip}:{body.email.lower()}"
    _login_limiter.check(throttle_key)

    user = db.query(User).filter(User.email == body.email).first()
    if not user or not user.is_active or not verify_password(body.password, user.hashed_password):
        _login_limiter.record(throttle_key)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Bad credentials")

    _login_limiter.reset(throttle_key)
    token = create_access_token(user.email, user.role.value)
    return TokenResponse(
        access_token=token,
        role=user.role,
        email=user.email,
        full_name=user.full_name,
    )


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user
