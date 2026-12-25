from fastapi import FastAPI
from fastapi import Depends, APIRouter, HTTPException
from....db.database import SessionLocal, engine, Base
from..models.user import User as UserModel
from ..schemas.user import UserCreate, UserLogin, User
from ....db.database import get_db
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..services.auth_service import hashed_password, authenticate_user, create_access_token, get_current_user
router = APIRouter()

@router.post("/users/register", response_model=User, status_code=201)
def register_user(user: UserCreate, db: Session = Depends(get_db)):
    user.hashed_password = hashed_password(user.hashed_password)
    db_user = UserModel(
        username=user.username,
        email=user.email,
        hashed_password=user.hashed_password,
        first_name=user.first_name,
        last_name=user.last_name,
        created_at=user.created_at
    )
    db.add(db_user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="That username or email is already taken.") from None
    db.refresh(db_user)
    return db_user

@router.post("/users/login")
async def login_user(user: UserLogin, db: Session = Depends(get_db)):
    db_user = authenticate_user(db, user.username, user.password)
    if not db_user:
        return {"error": "Invalid username or password"}
    access_token = create_access_token(data={"sub": db_user.username})
    return {"access_token": access_token, "token_type": "bearer"}

