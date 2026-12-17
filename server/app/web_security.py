"""Cookie sessions and a single-process training-project login throttle.

The refresh JWT is HttpOnly, SameSite=Lax, Secure on HTTPS. Browser requests
using this cookie must additionally send the matching double-submit CSRF token.
Never trust X-Forwarded-For from arbitrary peers; client.host is used directly.
For multi-replica deployments, replace the in-memory limiter with shared Redis.
"""
import hmac
import os
import threading
import time
from collections import defaultdict, deque
from fastapi import HTTPException, Request, Response
from .security import decode_claims

COOKIE_REFRESH = 'sportstat_refresh'
COOKIE_CSRF = 'sportstat_csrf'

def refresh_cookie_path():
    # Browser routes through /api/auth; isolated TestClient uses /auth.
    return '/' if os.getenv('TESTING')=='true' else '/api/auth'
WINDOW_SECONDS = 15 * 60
MAX_FAILURES = 5
_attempts: dict[str, deque[float]] = defaultdict(deque)
_lock = threading.Lock()


def client_ip(request: Request) -> str:
    return (request.client.host if request.client else '')[:45]


def check_login_attempts(identifier: str, request: Request) -> None:
    # The identifier isn't persisted; store only hashed email + IP in memory.
    import hashlib
    key=hashlib.sha256((client_ip(request) + '\0' + identifier.lower()).encode()).hexdigest()
    now = time.monotonic()
    with _lock:
        q = _attempts[key]
        while q and q[0] <= now - WINDOW_SECONDS:
            q.popleft()
        if len(q) >= MAX_FAILURES:
            raise HTTPException(status_code=429, detail='Слишком много попыток. Повторите вход позднее.', headers={'Retry-After':str(WINDOW_SECONDS)})


def record_failure(identifier: str, request: Request) -> None:
    import hashlib
    key=hashlib.sha256((client_ip(request) + '\0' + identifier.lower()).encode()).hexdigest()
    with _lock:
        _attempts[key].append(time.monotonic())


def clear_failures(identifier: str, request: Request) -> None:
    import hashlib
    key=hashlib.sha256((client_ip(request) + '\0' + identifier.lower()).encode()).hexdigest()
    with _lock:
        _attempts.pop(key, None)


def set_auth_cookies(response: Response, refresh_token: str) -> None:
    claims = decode_claims(refresh_token, 'refresh')
    is_secure = os.getenv('APP_ENV','development').lower() == 'production'
    # Refresh token cookie deliberately restricted to /auth endpoints.
    max_age = max(1, min(int(os.getenv('JWT_REFRESH_DAYS','7')), 30)) * 86400
    response.set_cookie(COOKIE_REFRESH,refresh_token,httponly=True,secure=is_secure,
                        samesite='lax',path=refresh_cookie_path(),max_age=max_age)
    response.set_cookie(COOKIE_CSRF,claims['csrf'],httponly=False,secure=is_secure,
                        samesite='lax',path='/',max_age=max_age)


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(COOKIE_REFRESH,path=refresh_cookie_path())
    response.delete_cookie(COOKIE_CSRF,path='/')


def require_cookie_csrf(request: Request, claims: dict) -> None:
    # The token from the header must match BOTH the refresh JWT claim and the cookie.
    csrf = request.headers.get('x-csrf-token','')
    cookie = request.cookies.get(COOKIE_CSRF,'')
    if not csrf or not cookie or not hmac.compare_digest(csrf,cookie) or not hmac.compare_digest(csrf,str(claims.get('csrf',''))):
        raise HTTPException(status_code=403,detail='CSRF-проверка не пройдена')
