.PHONY: install seed backend frontend dev test clean

# One-time setup: backend venv (uv, Python 3.12) + frontend deps.
install:
	cd backend && uv sync --extra dev
	cd web && npm install

# Load the demo dataset (6 customers) and run the full pipeline.
seed:
	cd backend && uv run python -m seed.load

# Run servers individually (two terminals) ...
backend:
	cd backend && uv run uvicorn app.main:app --reload --port 8000

frontend:
	cd web && npm run dev

# ... or both at once. Ctrl-C stops both (kills the process group).
dev:
	@echo "→ backend http://localhost:8000  ·  frontend http://localhost:5173  (Ctrl-C stops both)"
	@trap 'kill 0' EXIT INT TERM; \
		( cd backend && exec uv run uvicorn app.main:app --port 8000 --log-level warning ) & \
		( cd web && exec npm run dev ) & \
		wait

test:
	cd backend && uv run pytest -q

clean:
	rm -f backend/nixo.db
