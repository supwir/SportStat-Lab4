"""Password hashing, bounded-lifetime JWT access and refresh tokens."""
import os
import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID
import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from .database import get_db
from .models import User

SECRET = os.getenv('JWT_SECRET')
if not SECRET:
    raise RuntimeError('JWT_SECRET must be set via environment; see .env.example')
ALGORITHM = 'HS256'
bearer = HTTPBearer(auto_error=False)


def validate_production_settings():
    if os.getenv('APP_ENV', 'development').lower() == 'production':
        if len(SECRET) < 32 or SECRET.startswith(('DEV-ONLY', 'replace_this_', 'changeme')):
            raise RuntimeError('Production requires a strong JWT_SECRET (at least 32 characters)')
        if os.getenv('SEED_DEMO', 'false').lower() in ('true','yes','1'):
            raise RuntimeError('SEED_DEMO must be false in production')


def hash_password(value: str) -> str:
    return bcrypt.hashpw(value.encode('utf-8'), bcrypt.gensalt()).decode('ascii')


def verify_password(value: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(value.encode('utf-8'), hashed.encode('ascii'))
    except (ValueError, TypeError):
        return False


def make_token(user: User, token_type: str = 'access') -> str:
    if token_type not in ('access', 'refresh'):
        raise ValueError('Unsupported token type')
    minutes = max(1, min(int(os.getenv('JWT_ACCESS_MINUTES', '60')), 1440))
    days = max(1, min(int(os.getenv('JWT_REFRESH_DAYS', '7')), 30))
    ttl = timedelta(minutes=minutes) if token_type == 'access' else timedelta(days=days)
    now = datetime.now(timezone.utc)
    payload={'sub': str(user.id), 'iat': now, 'exp': now + ttl, 'typ': token_type, 'ver': user.token_version}
    if token_type=='refresh':
        payload['csrf']=secrets.token_urlsafe(32)
    return jwt.encode(payload, SECRET, algorithm=ALGORITHM)


def decode_claims(raw: str, expected_type: str = 'access') -> dict:
    try:
        payload = jwt.decode(raw, SECRET, algorithms=[ALGORITHM], options={'require': ['sub','exp','iat','typ']})
        if payload['typ'] != expected_type:
            raise jwt.InvalidTokenError('Wrong token type')
        UUID(payload['sub'])
        return payload
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail='Недействительная или истёкшая сессия')


def decode_token(raw: str, expected_type: str = 'access') -> UUID:
    return UUID(decode_claims(raw, expected_type)['sub'])


def verified_token_user(db: Session, raw: str, expected_type: str = 'access') -> User:
    claims = decode_claims(raw, expected_type)
    user = db.get(User, UUID(claims['sub']))
    if user is None or claims.get('ver') != user.token_version:
        raise HTTPException(status_code=401, detail='Сессия отозвана или учётная запись отсутствует')
    return user


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if not credentials or credentials.scheme.lower() != 'bearer':
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Необходимо войти в аккаунт')
    return verified_token_user(db, credentials.credentials)


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != 'admin':
        raise HTTPException(status_code=403, detail='Доступ разрешён только администратору')
    return user
