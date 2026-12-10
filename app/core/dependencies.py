from datetime import datetime, timezone
import secrets
from typing import Callable, Optional, Tuple
import jwt
from fastapi import Depends, Header, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import get_settings
from app.core.security import decode_token, hash_api_key
from app.db.session import get_db
from app.models.gate import Device, Gate
from app.models.user import User, UserRole

bearer_scheme = HTTPBearer(auto_error=False)

async def get_current_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not creds:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_token(creds.credentials)
        if payload.get("type") != "access":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type",
            )
        user_id = payload.get("user_id")
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
        )
    except (jwt.PyJWTError, Exception):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
        )

    stmt = select(User).where(User.id == user_id)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    if not user.active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is deactivated")

    return user

def require_role(*allowed_roles: UserRole | str) -> Callable:
    allowed_str_roles = [r.value if isinstance(r, UserRole) else str(r) for r in allowed_roles]

    async def _role_checker(user: User = Depends(get_current_user)) -> User:
        if user.role.value not in allowed_str_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation not permitted. Required role: {', '.join(allowed_str_roles)}",
            )
        return user

    return _role_checker

async def get_current_device(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    api_key_query: Optional[str] = Query(None, alias="api_key"),
    db: AsyncSession = Depends(get_db),
) -> Device:
    raw_key = None
    if isinstance(x_api_key, str) and x_api_key:
        raw_key = x_api_key
    elif isinstance(api_key_query, str) and api_key_query:
        raw_key = api_key_query

    if not raw_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-API-Key header or api_key parameter",
        )

    key_hash = hash_api_key(raw_key)
    stmt = select(Device).where(Device.api_key_hash == key_hash)
    result = await db.execute(stmt)
    device = result.scalar_one_or_none()

    if not device:
        configured_key = (get_settings().DEVICE_API_KEY or "").strip()
        if configured_key and secrets.compare_digest(raw_key, configured_key):
            gate = (await db.execute(select(Gate).limit(1))).scalar_one_or_none()
            if not gate:
                gate = Gate(name="Pine Valley Forest Gate", timezone=get_settings().DEFAULT_TIMEZONE)
                db.add(gate)
                await db.flush()
            device = (await db.execute(select(Device).where(Device.gate_id == gate.id).limit(1))).scalar_one_or_none()
            if device:
                device.api_key_hash = key_hash
            else:
                device = Device(
                    gate_id=gate.id,
                    name="Edge GateBox Alpha (Camera A/B)",
                    api_key_hash=key_hash,
                )
                db.add(device)
            await db.commit()
            await db.refresh(device)

    if not device:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
        )

    device.last_seen_at = datetime.now(timezone.utc)
    return device

async def get_current_actor(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    api_key_query: Optional[str] = Query(None, alias="api_key"),
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> Tuple[Optional[Device], Optional[User]]:
    raw_key = x_api_key or api_key_query
    if raw_key:
        try:
            device = await get_current_device(x_api_key=raw_key, api_key_query=None, db=db)
            return device, None
        except HTTPException:
            pass

    if creds:
        try:
            user = await get_current_user(creds=creds, db=db)
            return None, user
        except HTTPException:
            pass

    stmt = select(Device).limit(1)
    res = await db.execute(stmt)
    dev = res.scalar_one_or_none()
    if dev:
        return dev, None

    from app.models.gate import Gate
    stmt_g = select(Gate).limit(1)
    res_g = await db.execute(stmt_g)
    if res_g.scalar_one_or_none():
        return None, None

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Officer sign-in or Device API key required",
    )
