"""FastAPI dependencies for authenticated routes."""

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from ...db.database import get_db
from .models.user import User
from .services.auth_service import ALGORITHM, SECRET_KEY

# auto_error=False so a missing header gets our 401 (HTTPBearer's default is a 403).
_bearer = HTTPBearer(auto_error=False)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def require_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    """Resolve the `Authorization: Bearer <token>` header to a user, or answer 401."""
    if credentials is None:
        raise _unauthorized("Not signed in")
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise _unauthorized("Your session has expired. Please sign in again.") from None
    except jwt.PyJWTError:
        raise _unauthorized("Invalid token") from None

    username = payload.get("sub")
    user = db.query(User).filter(User.username == username).first() if username else None
    if user is None:
        raise _unauthorized("Invalid token")
    return user


def optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User | None:
    """Like require_user, but no header means anonymous (None). A bad or expired token is still a 401."""
    if credentials is None:
        return None
    return require_user(credentials, db)
