.PHONY: dev migrate seed retention clean

PYTHON ?= .venv/bin/python
ALEMBIC ?= .venv/bin/alembic

help:
	@echo "Available commands:"
	@echo "  make dev                - Start backend API (8000) and frontend dev server (5173)"
	@echo "  make migrate            - Run database migrations"
	@echo "  make seed               - Seed admin user, default gate, and device API key"
	@echo "  make retention          - Run media retention cleanup job"
	@echo "  make camera             - Start local/USB webcam monitor"
	@echo "  make camera-highspeed   - Start 60 km/h calibrated camera gateway"
	@echo "  make camera-record      - Start webcam with continuous HDD recording"
	@echo "  make camera-dual-record - Start dual-camera gateway with continuous HDD recording"
	@echo "  make edge-agent         - Run edge gate box agent on port 5000"
	@echo "  make edge-simulate      - Run live background vehicle simulator"
	@echo "  make upgrade-tracker    - Pull latest updates from upstream vehicle_detection_tracker"
	@echo "  make frontend-dev       - Run Vite React dashboard dev server"
	@echo "  make frontend-build     - Build production React dashboard bundle"
	@echo "  make reset-data         - Clear detections and reset daily serial counter"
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
	@$(PYTHON) -c "import httpx; \
r = httpx.post('http://localhost:8000/api/v1/auth/login', json={'username':'admin','password':'AdminGatePassword2026!'}); \
token = r.json()['access_token']; \
httpx.post('http://localhost:8000/api/v1/detections/clear-all', headers={'Authorization': f'Bearer {token}'}); \
print('Operational Register Cleared & Reset: Day Serial is now #001')"

edge-agent:
	$(PYTHON) edge/gatebox_agent.py --port 5000

edge-simulate:
	$(PYTHON) scripts/edge_camera_gateway.py --simulate

dev:
	npm run dev

frontend-dev:
	cd frontend && npm run dev

frontend-build:
	cd frontend && npm run build

migrate:
	$(ALEMBIC) upgrade head

seed:
	$(PYTHON) -m app.scripts.seed

retention:
	$(PYTHON) -m app.scripts.retention

clean:
	rm -rf __pycache__ */__pycache__ */*/__pycache__ media_storage/*
