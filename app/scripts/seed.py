import asyncio
import os
import secrets
from sqlalchemy import inspect, select, text
from app.config import get_settings
from app.core.security import hash_api_key, hash_password
from app.db.base import Base
from app.db.session import async_session_factory, engine
import app.models
from app.models.gate import Device, Gate
from app.models.user import User, UserRole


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


async def ensure_baseline_data(session_maker=None, quiet: bool = False) -> None:
    factory = session_maker or async_session_factory
    settings = get_settings()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_ensure_detection_columns)

    async with factory() as db:
        admin_res = await db.execute(select(User).where(User.username == "admin"))
        admin = admin_res.scalar_one_or_none()
        if not admin:
            admin = User(
                username="admin",
                password_hash=hash_password("AdminGatePassword2026!"),
                role=UserRole.ADMIN,
                active=True,
            )
            db.add(admin)
            if not quiet:
                print("Created Admin User: username='admin'")

        reviewer_res = await db.execute(select(User).where(User.username == "reviewer"))
        if not reviewer_res.scalar_one_or_none():
            reviewer = User(
                username="reviewer",
                password_hash=hash_password("ReviewerPass2026!"),
                role=UserRole.REVIEWER,
                active=True,
            )
            db.add(reviewer)
            if not quiet:
                print("Created Reviewer User: username='reviewer'")

        viewer_res = await db.execute(select(User).where(User.username == "viewer"))
        if not viewer_res.scalar_one_or_none():
            viewer = User(
                username="viewer",
                password_hash=hash_password("ViewerPass2026!"),
                role=UserRole.VIEWER,
                active=True,
            )
            db.add(viewer)
            if not quiet:
                print("Created Viewer User: username='viewer'")

        gate_res = await db.execute(select(Gate).limit(1))
        gate = gate_res.scalar_one_or_none()
        if not gate:
            gate = Gate(name="Pine Valley Forest Gate", timezone=settings.DEFAULT_TIMEZONE)
            db.add(gate)
            await db.flush()
            if not quiet:
                print(f"Created Gate: name='{gate.name}' (id={gate.id}, timezone='{gate.timezone}')")

        configured_key = (settings.DEVICE_API_KEY or os.getenv("DEVICE_API_KEY") or "").strip()
        raw_api_key = configured_key or f"gate_key_{secrets.token_urlsafe(32)}"
        key_hash = hash_api_key(raw_api_key)

        device_res = await db.execute(select(Device).where(Device.gate_id == gate.id).limit(1))
        device = device_res.scalar_one_or_none()
        if not device:
            device = Device(
                gate_id=gate.id,
                name="Edge GateBox Alpha (Camera A/B)",
                api_key_hash=key_hash,
            )
            db.add(device)
            await db.commit()
            if not quiet:
                print(f"Created Gate Device: name='{device.name}' (id={device.id})")
                print("=" * 60)
                print("EDGE DEVICE API KEY:")
                print(f"  X-API-Key: {raw_api_key}")
                print("=" * 60)
        else:
            if configured_key and device.api_key_hash != key_hash:
                device.api_key_hash = key_hash
            await db.commit()
            if not quiet:
                print(f"Device ready: id={device.id} ({device.name})")
                print("=" * 60)


async def seed(session_maker=None) -> None:
    print("=" * 60)
    print("SEEDING VEHICLE GATE MONITORING SYSTEM")
    print("=" * 60)
    await ensure_baseline_data(session_maker=session_maker, quiet=False)
    print("Seeding completed successfully.")


if __name__ == "__main__":
    asyncio.run(seed())
