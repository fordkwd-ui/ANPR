import argparse
import asyncio
import getpass
import os
import secrets
import sys
from typing import Optional
from sqlalchemy import inspect, select, text
from app.config import get_settings
from app.core.security import hash_api_key, hash_password
from app.db.base import Base
from app.db.session import async_session_factory, engine
import app.models
from app.models.gate import Device, Gate
from app.models.user import User, UserRole

_REJECTED_PASSWORDS = {
    "admingatepassword2026!",
    "reviewerpass2026!",
    "viewerpass2026!",
    "admin123",
    "password",
    "changeme",
    "password123",
}


def _ensure_detection_columns(sync_conn) -> None:
    inspector = inspect(sync_conn)
    if "detections" not in inspector.get_table_names():
        return
    existing_cols = {col["name"] for col in inspector.get_columns("detections")}
    ddl_map = {
        "vehicle_type_confidence": "FLOAT",
        "plate_image_key": "VARCHAR(255)",
        "vehicle_image_key": "VARCHAR(255)",
    }
    for col_name, col_type in ddl_map.items():
        if col_name not in existing_cols:
            sync_conn.execute(text(f"ALTER TABLE detections ADD COLUMN {col_name} {col_type}"))


async def ensure_runtime_schema() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_ensure_detection_columns)


def _validate_bootstrap_password(password: str) -> str:
    cleaned = (password or "").strip()
    if len(cleaned) < 12:
        raise ValueError("Password must be at least 12 characters")
    if cleaned.lower() in _REJECTED_PASSWORDS:
        raise ValueError("Password uses a rejected default value")
    return cleaned


def _resolve_password(password_env: Optional[str], password_stdin: bool) -> Optional[str]:
    if password_env:
        val = os.getenv(password_env, "")
        if not val:
            raise ValueError(f"Environment variable '{password_env}' is not set or empty")
        return _validate_bootstrap_password(val)
    if password_stdin:
        val = sys.stdin.readline().rstrip("\r\n")
        return _validate_bootstrap_password(val)
    if not sys.stdin.isatty():
        return None
    pw1 = getpass.getpass("Enter password (>= 12 chars): ")
    pw2 = getpass.getpass("Confirm password: ")
    if pw1 != pw2:
        raise ValueError("Passwords do not match")
    return _validate_bootstrap_password(pw1)


async def bootstrap(
    username: str,
    role: UserRole,
    password: Optional[str],
    rotate: bool = False,
    rotate_device_key: bool = False,
    gate_name: str = "Main Gate",
    session_maker=None,
) -> None:
    factory = session_maker or async_session_factory
    settings = get_settings()

    await ensure_runtime_schema()

    async with factory() as db:
        user_res = await db.execute(select(User).where(User.username == username))
        existing_user = user_res.scalar_one_or_none()
        if existing_user:
            if rotate:
                if not password:
                    raise ValueError("Password is required when using --rotate")
                existing_user.password_hash = hash_password(password)
                existing_user.role = role
                existing_user.active = True
                existing_user.failed_logins = 0
                existing_user.locked_until = None
                print(f"Rotated credentials for existing user '{username}' (role={role.value})")
            else:
                print(f"Preserved existing user '{username}' (pass --rotate to update password)")
        else:
            if not password:
                raise ValueError(
                    "Password is required to create initial user; pass --password-env, --password-stdin, or run interactively"
                )
            user = User(
                username=username,
                password_hash=hash_password(password),
                role=role,
                active=True,
            )
            db.add(user)
            print(f"Created user '{username}' (role={role.value})")

        gate_res = await db.execute(select(Gate).limit(1))
        gate = gate_res.scalar_one_or_none()
        if not gate:
            gate = Gate(name=gate_name, timezone=settings.DEFAULT_TIMEZONE)
            db.add(gate)
            await db.flush()
            print(f"Created Gate '{gate.name}' (id={gate.id}, timezone='{gate.timezone}')")

        configured_key = (settings.DEVICE_API_KEY or os.getenv("DEVICE_API_KEY") or "").strip()
        device_res = await db.execute(select(Device).where(Device.gate_id == gate.id).limit(1))
        device = device_res.scalar_one_or_none()
        if not device:
            raw_api_key = configured_key or f"gate_key_{secrets.token_urlsafe(32)}"
            device = Device(
                gate_id=gate.id,
                name="Edge GateBox",
                api_key_hash=hash_api_key(raw_api_key),
            )
            db.add(device)
            await db.commit()
            print(f"Created Gate Device '{device.name}' (id={device.id})")
            if not configured_key:
                print(f"Generated DEVICE_API_KEY (store in .env): {raw_api_key}")
        else:
            if rotate_device_key:
                raw_api_key = configured_key or f"gate_key_{secrets.token_urlsafe(32)}"
                device.api_key_hash = hash_api_key(raw_api_key)
                print(f"Rotated DEVICE_API_KEY for device id={device.id}")
                if not configured_key:
                    print(f"Generated DEVICE_API_KEY (store in .env): {raw_api_key}")
            elif configured_key:
                device.api_key_hash = hash_api_key(configured_key)
            await db.commit()
            print(f"Gate Device ready (id={device.id})")


def main() -> None:
    parser = argparse.ArgumentParser(description="Bootstrap gate ANPR user accounts and device credentials")
    parser.add_argument("--username", default="admin", help="Username to create or update (default: admin)")
    parser.add_argument(
        "--role",
        default="admin",
        choices=["admin", "reviewer", "viewer"],
        help="User role (default: admin)",
    )
    parser.add_argument("--password-env", default=None, help="Environment variable holding user password")
    parser.add_argument("--password-stdin", action="store_true", help="Read user password from stdin")
    parser.add_argument("--rotate", action="store_true", help="Rotate password for an existing account")
    parser.add_argument("--rotate-device-key", action="store_true", help="Rotate edge DEVICE_API_KEY")
    parser.add_argument("--gate-name", default="Main Gate", help="Default gate name if creating a new database")
    args = parser.parse_args()

    try:
        pwd = _resolve_password(args.password_env, args.password_stdin)
    except ValueError as err:
        print(f"Bootstrap error: {err}", file=sys.stderr)
        sys.exit(1)

    try:
        asyncio.run(
            bootstrap(
                username=args.username.strip(),
                role=UserRole(args.role),
                password=pwd,
                rotate=args.rotate,
                rotate_device_key=args.rotate_device_key,
                gate_name=args.gate_name,
            )
        )
    except ValueError as err:
        print(f"Bootstrap error: {err}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
