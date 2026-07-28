.PHONY: install train test run docker clean

install:            ## install backend dependencies
	pip install -r backend/requirements.txt

train:              ## train the RL market maker (writes data/rl_qtable.pkl)
	cd backend && python scripts/train_rl.py --episodes 600

test:               ## run the matching-engine and metrics unit tests
	cd backend && python tests/test_book.py && python tests/test_metrics.py

benchmark:          ## print a strategy comparison table to the console
	cd backend && python scripts/benchmark.py

run:                ## start the API + UI on http://localhost:8000
	cd backend && uvicorn app.main:app --reload --port 8000

docker:             ## build and run via docker compose
	docker compose up --build

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
