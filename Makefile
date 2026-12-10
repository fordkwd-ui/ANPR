.PHONY: dev bootstrap demo migrate seed retention clean

PYTHON ?= .venv/bin/python
ALEMBIC ?= .venv/bin/alembic

help:
	@echo "Available commands:"
	@echo "  make dev                - Start backend API (8000) and frontend dev server (5173)"
	@echo "  make migrate            - Run database migrations"
	@echo "  make bootstrap          - Interactive bootstrap of initial admin account & device key"
	@echo "  make demo               - Run isolated DEMO_MODE server on port 8000"
	@echo "  make retention          - Run media retention cleanup job"
	@echo "  make camera             - Start local/USB webcam monitor"
	@echo "  make camera-highspeed   - Start 60 km/h calibrated camera gateway"
	@echo "  make camera-record      - Start webcam with continuous HDD recording"
	@echo "  make camera-dual-record - Start dual-camera gateway with continuous HDD recording"
	@echo "  make edge-agent         - Run edge gate box agent on port 5000"
	@echo "  make upgrade-tracker    - Pull latest updates from upstream vehicle_detection_tracker"
	@echo "  make frontend-dev       - Run Vite React dashboard dev server"
	@echo "  make frontend-build     - Build production React dashboard bundle"
	@echo "  make reset-data         - Clear detections using ANPR_ADMIN_USER/ANPR_ADMIN_PASS or prompt"
	@echo "  make clean              - Remove cache and temporary files"

upgrade-tracker:
	@echo "Pulling latest upstream updates for vehicle_detection_tracker..."
	@git -C modules/vehicle_detection_tracker pull origin main 2>/dev/null || git -C modules/vehicle_detection_tracker pull origin master

camera:
	$(PYTHON) scripts/edge_camera_gateway.py --camera 0

camera-highspeed:
	$(PYTHON) scripts/edge_camera_gateway.py --camera 0 --trap-distance 6.0 --speed-limit 60

camera-record:
	$(PYTHON) scripts/edge_camera_gateway.py --camera 0 --trap-distance 6.0 --speed-limit 60 --record --record-dir ./recordings --record-segment 10 --record-min-free-gb 5

camera-dual-record:
	$(PYTHON) scripts/edge_camera_gateway.py --camera 0 --cargo-camera 1 --trap-distance 6.0 --speed-limit 60 --record --record-dir ./recordings --record-segment 10 --record-min-free-gb 5

reset-data:
	@$(PYTHON) -c "import os, getpass, httpx; \
user = os.getenv('ANPR_ADMIN_USER') or input('Admin username [admin]: ').strip() or 'admin'; \
pwd = os.getenv('ANPR_ADMIN_PASS') or getpass.getpass('Admin password: '); \
r = httpx.post('http://localhost:8000/api/v1/auth/login', json={'username': user, 'password': pwd}); \
r.raise_for_status(); \
token = r.json()['access_token']; \
c = httpx.post('http://localhost:8000/api/v1/detections/clear-all', headers={'Authorization': f'Bearer {token}'}); \
c.raise_for_status(); \
print('Operational Register Cleared & Reset: Day Serial is now #001')"

edge-agent:
	$(PYTHON) edge/gatebox_agent.py --port 5000

bootstrap:
	$(PYTHON) -m app.scripts.seed --username admin --role admin

demo:
	DEMO_MODE=true $(ALEMBIC) upgrade head
	DEMO_MODE=true $(PYTHON) -m app.scripts.seed --username admin --role admin
	DEMO_MODE=true $(PYTHON) -m uvicorn app.main:app --host 127.0.0.1 --port 8000

dev:
	npm run dev

frontend-dev:
	cd frontend && npm run dev

frontend-build:
	cd frontend && npm run build

migrate:
	$(ALEMBIC) upgrade head

seed:
	$(PYTHON) -m app.scripts.seed --username admin --role admin

retention:
	$(PYTHON) -m app.scripts.retention

clean:
	rm -rf __pycache__ */__pycache__ */*/__pycache__ media_storage/*
