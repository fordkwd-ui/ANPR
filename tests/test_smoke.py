import os
import pathlib
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import httpx
import pytest
from pydantic import ValidationError
from app.config import Settings

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def _wait_server(base_url: str, timeout: float = 20.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            r = httpx.get(f"{base_url}/health", timeout=2.0)
            if r.status_code == 200:
                return r.json()
        except Exception:
            pass
        time.sleep(0.25)
    raise RuntimeError(f"Server at {base_url} failed to become healthy")


def test_jwt_secret_validation():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, JWT_SECRET="")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, JWT_SECRET="short-secret")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, JWT_SECRET="change-this-jwt-secret-in-production")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, JWT_SECRET="super-secret-key-forest-gate-change-in-prod-2026")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, JWT_SECRET="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")
    valid = Settings(_env_file=None, JWT_SECRET="V9xK2mQp8Rt4Yw7Zb1Lc6Nf3Hj5Ds0Aq9Eu2Gv")
    assert len(valid.JWT_SECRET) >= 32


def test_explicit_bootstrap_and_rotation_preserve_data(tmp_path):
    db_file = tmp_path / "boot.db"
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_file}"
    env["JWT_SECRET"] = "B4mT8xQp2Ln9Wk5Rz7Cv1Hj6Fs3Da0Yq8Eu4Gv"

    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=REPO_ROOT, env=env, check=True)

    fail_no_pw = subprocess.run(
        [sys.executable, "-m", "app.scripts.seed", "--username", "admin"],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    assert fail_no_pw.returncode != 0

    env_weak = dict(env, BOOT_PASS="AdminGatePassword2026!")
    fail_weak = subprocess.run(
        [sys.executable, "-m", "app.scripts.seed", "--username", "admin", "--password-env", "BOOT_PASS"],
        cwd=REPO_ROOT,
        env=env_weak,
        capture_output=True,
        text=True,
    )
    assert fail_weak.returncode != 0

    env_ok = dict(env, BOOT_PASS="StrongAdminPass9876!")
    subprocess.run(
        [sys.executable, "-m", "app.scripts.seed", "--username", "admin", "--role", "admin", "--password-env", "BOOT_PASS"],
        cwd=REPO_ROOT,
        env=env_ok,
        check=True,
    )

    con = sqlite3.connect(str(db_file))
    users = con.execute("SELECT username, role FROM users").fetchall()
    assert users == [("admin", "ADMIN")]
    con.execute(
        """INSERT INTO detections (
            id, event_uid, gate_id, camera_id, captured_at, received_at, day_serial,
            plate_raw, plate, plate_valid, plate_conf,
            vehicle_type, load_type, load_conf, load_source, status, media_ready, created_at, updated_at
        ) VALUES ('11111111111111111111111111111111', 'evt-keep-1', 1, 'cam-a', '2026-12-01T10:00:00',
            '2026-12-01T10:00:00', 1, 'KA01AB1234', 'KA01AB1234', 1, 0.99,
            'CAR', 'EMPTY', 1.0, 'AUTO', 'VERIFIED', 0, '2026-12-01T10:00:00', '2026-12-01T10:00:00')"""
    )
    con.commit()
    con.close()

    env_rot = dict(env, BOOT_PASS="NewRotatedPass65432!")
    subprocess.run(
        [sys.executable, "-m", "app.scripts.seed", "--username", "admin", "--role", "admin", "--password-env", "BOOT_PASS", "--rotate", "--rotate-device-key"],
        cwd=REPO_ROOT,
        env=env_rot,
        check=True,
    )
    con2 = sqlite3.connect(str(db_file))
    assert con2.execute("SELECT COUNT(*) FROM detections WHERE event_uid='evt-keep-1'").fetchone()[0] == 1
    con2.close()


def test_demo_off_and_on_security_workflow(tmp_path):
    prod_db = tmp_path / "prod.db"
    demo_db = tmp_path / "demo.db"
    prod_media = tmp_path / "prod_media"
    demo_media = tmp_path / "demo_media"
    prod_media.mkdir()
    demo_media.mkdir()

    base_env = os.environ.copy()
    base_env["DATABASE_URL"] = f"sqlite+aiosqlite:///{prod_db}"
    base_env["DEMO_DATABASE_URL"] = f"sqlite+aiosqlite:///{demo_db}"
    base_env["STORAGE_DRIVER"] = "local"
    base_env["STORAGE_LOCAL_DIR"] = str(prod_media)
    base_env["DEMO_MEDIA_DIR"] = str(demo_media)
    base_env["JWT_SECRET"] = "C7pL3zXv9Rm2Kd6Wt8Nq4Jb1Hs5Fy0Ea9Gu3Mv"
    base_env["DEVICE_API_KEY"] = "smoke-test-device-key-2026"
    base_env["CORS_ORIGINS"] = '["*"]'

    env_off = dict(base_env, DEMO_MODE="false", ADM_PW="AdminStrongPass1234!", VW_PW="ViewerStrongPass1234!")
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=REPO_ROOT, env=env_off, check=True)
    subprocess.run([sys.executable, "-m", "app.scripts.seed", "--username", "admin", "--role", "admin", "--password-env", "ADM_PW"], cwd=REPO_ROOT, env=env_off, check=True)
    subprocess.run([sys.executable, "-m", "app.scripts.seed", "--username", "viewer", "--role", "viewer", "--password-env", "VW_PW"], cwd=REPO_ROOT, env=env_off, check=True)

    proc_off = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "18801", "--log-level", "warning"],
        cwd=REPO_ROOT,
        env=env_off,
    )
    try:
        u_off = "http://127.0.0.1:18801"
        health_off = _wait_server(u_off)
        assert health_off["demo_mode"] is False

        bad_login = httpx.post(f"{u_off}/api/v1/auth/login", json={"username": "admin", "password": "AdminGatePassword2026!"}, timeout=5)
        assert bad_login.status_code == 401

        adm_tok = httpx.post(f"{u_off}/api/v1/auth/login", json={"username": "admin", "password": "AdminStrongPass1234!"}, timeout=5).json()["access_token"]
        vw_tok = httpx.post(f"{u_off}/api/v1/auth/login", json={"username": "viewer", "password": "ViewerStrongPass1234!"}, timeout=5).json()["access_token"]
        adm_hdr = {"Authorization": f"Bearer {adm_tok}"}
        vw_hdr = {"Authorization": f"Bearer {vw_tok}"}

        assert httpx.post(f"{u_off}/api/v1/events/simulate", timeout=5).status_code == 401
        assert httpx.post(f"{u_off}/api/v1/events/simulate", headers=vw_hdr, timeout=5).status_code == 403
        assert httpx.post(f"{u_off}/api/v1/events/simulate", headers=adm_hdr, timeout=5).status_code == 403

        assert httpx.get(f"{u_off}/api/v1/detections", timeout=5).status_code == 401
        assert httpx.get(f"{u_off}/api/v1/detections", headers=vw_hdr, timeout=5).status_code == 200
        assert httpx.get(f"{u_off}/api/v1/detections/export.csv", timeout=5).status_code == 401
        assert httpx.get(f"{u_off}/api/v1/detections/export.csv", headers=vw_hdr, timeout=5).status_code == 403
        assert httpx.get(f"{u_off}/api/v1/detections/export.csv", headers=adm_hdr, timeout=5).status_code == 200
    finally:
        proc_off.terminate()
        proc_off.wait(timeout=5)

    env_on = dict(base_env, DEMO_MODE="true", ADM_PW="DemoAdminStrongPass123!", VW_PW="DemoViewerStrongPass123!")
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=REPO_ROOT, env=env_on, check=True)
    subprocess.run([sys.executable, "-m", "app.scripts.seed", "--username", "admin", "--role", "admin", "--password-env", "ADM_PW"], cwd=REPO_ROOT, env=env_on, check=True)
    subprocess.run([sys.executable, "-m", "app.scripts.seed", "--username", "viewer", "--role", "viewer", "--password-env", "VW_PW"], cwd=REPO_ROOT, env=env_on, check=True)

    proc_on = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "18802", "--log-level", "warning"],
        cwd=REPO_ROOT,
        env=env_on,
    )
    try:
        u_on = "http://127.0.0.1:18802"
        health_on = _wait_server(u_on)
        assert health_on["demo_mode"] is True

        adm_tok = httpx.post(f"{u_on}/api/v1/auth/login", json={"username": "admin", "password": "DemoAdminStrongPass123!"}, timeout=5).json()["access_token"]
        vw_tok = httpx.post(f"{u_on}/api/v1/auth/login", json={"username": "viewer", "password": "DemoViewerStrongPass123!"}, timeout=5).json()["access_token"]
        adm_hdr = {"Authorization": f"Bearer {adm_tok}"}
        vw_hdr = {"Authorization": f"Bearer {vw_tok}"}

        assert httpx.post(f"{u_on}/api/v1/events/simulate", timeout=5).status_code == 401
        assert httpx.post(f"{u_on}/api/v1/events/simulate", headers=vw_hdr, timeout=5).status_code == 403

        sim = httpx.post(f"{u_on}/api/v1/events/simulate", headers=adm_hdr, timeout=10)
        assert sim.status_code == 200, sim.text
        ev = sim.json()
        assert ev["plate"].startswith("ZZ")
        assert ev["camera_id"] == "demo-simulator"
        assert httpx.get(f"{u_on}{ev['thumbnails']['plate']}", timeout=5).status_code == 200
        assert httpx.get(f"{u_on}{ev['thumbnails']['vehicle']}", timeout=5).status_code == 200

        assert list(prod_media.rglob("*")) == []
        assert any(demo_media.rglob("*.jpg"))

        det_list = httpx.get(f"{u_on}/api/v1/detections", headers=adm_hdr, timeout=5)
        assert det_list.status_code == 200 and len(det_list.json()["items"]) == 1

        patch_r = httpx.patch(
            f"{u_on}/api/v1/detections/{ev['id']}",
            headers=adm_hdr,
            json={"plate": "ZZ99DM9999", "vehicle_type": "truck"},
            timeout=5,
        )
        assert patch_r.status_code == 200 and patch_r.json()["plate"] == "ZZ99DM9999"

        assert httpx.get(f"{u_on}/api/v1/detections/export.csv", headers=vw_hdr, timeout=5).status_code == 403
        csv_r = httpx.get(f"{u_on}/api/v1/detections/export.csv", headers=adm_hdr, timeout=5)
        assert csv_r.status_code == 200 and "ZZ99DM9999" in csv_r.text
    finally:
        proc_on.terminate()
        proc_on.wait(timeout=5)
