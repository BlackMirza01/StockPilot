from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import InvalidTokenError
from sqlalchemy.orm import Session

from app.auth import decode_token
from app.db import get_db
from app.models import Role, User

bearer = HTTPBearer(auto_error=False)

DbDep = Annotated[Session, Depends(get_db)]

# rough rank so require_roles can do "at least X"
ROLE_RANK = {
    Role.viewer: 0,
    Role.operator: 1,
    Role.buyer: 2,
    Role.admin: 3,
}


def get_current_user(
    db: DbDep,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    try:
        payload = decode_token(creds.credentials)
        email = payload.get("sub")
    except InvalidTokenError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from exc
    user = db.query(User).filter(User.email == email).first()
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="User inactive or missing")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*allowed: Role) -> Callable:
    """Allow listed roles. Admin always passes."""

    def _checker(user: CurrentUser) -> User:
        if user.role == Role.admin:
            return user
        if user.role not in allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Insufficient role")
        return user

    return _checker


# convenience deps
AdminUser = Annotated[User, Depends(require_roles(Role.admin))]
WriteStockUser = Annotated[User, Depends(require_roles(Role.operator, Role.admin))]
BuyerUser = Annotated[User, Depends(require_roles(Role.buyer, Role.admin))]
# buyers + operators + admins can mutate most things; viewers cannot
MutatingUser = Annotated[User, Depends(require_roles(Role.operator, Role.buyer, Role.admin))]
