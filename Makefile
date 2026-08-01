.PHONY: run test data clean

run:
	PYTHONPATH=backend python -m uvicorn app.main:app --host 0.0.0.0 --port 8000

test:
	PYTHONPATH=backend pytest -q backend/tests/test_api.py

data:
	python scripts/generate_data.py

clean:
	rm -f trueclassic_demo.db
	rm -rf .pytest_cache backend/**/__pycache__
