from datetime import datetime, timedelta, timezone
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from app.config import settings
from app.db import SessionLocal
from app.models import User

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class AuthService:
    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        return pwd_context.verify(plain_password, hashed_password)

    @staticmethod
    def get_password_hash(password: str) -> str:
        return pwd_context.hash(password)

    @staticmethod
    def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
        to_encode = data.copy()
        if expires_delta:
            expire = datetime.now(timezone.utc) + expires_delta
        else:
            expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        to_encode.update({"exp": expire})
        encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
        return encoded_jwt

    @staticmethod
    def decode_token(token: str) -> Optional[dict]:
        try:
            payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
            return payload
        except JWTError:
            return None

    @staticmethod
    def get_user_by_email(email: str) -> Optional[dict]:
        with SessionLocal() as db:
            user = db.query(User).filter(User.email == email).first()
            if not user:
                return None
            return {"email": user.email, "hashed_password": user.hashed_password, "is_verified": user.is_verified}

    @staticmethod
    def create_user(email: str, password: str) -> dict:
        hashed_password = AuthService.get_password_hash(password)
        user = User(email=email, hashed_password=hashed_password, is_verified=False)
        with SessionLocal() as db:
            db.add(user)
            db.commit()
            db.refresh(user)
            return {"email": user.email, "hashed_password": user.hashed_password, "is_verified": user.is_verified}

    @staticmethod
    def verify_user(email: str):
        with SessionLocal() as db:
            user = db.query(User).filter(User.email == email).first()
            if not user:
                return False
            user.is_verified = True
            db.add(user)
            db.commit()
            return True
