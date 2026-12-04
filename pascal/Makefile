PYTHON ?= python
FILE ?=

.PHONY: test cov run clean

test:
	$(PYTHON) -m pytest

cov:
	$(PYTHON) -m pytest --cov=interpreter --cov-report=term-missing

run:
	$(PYTHON) main.py $(FILE)

clean:
	$(PYTHON) -c "import pathlib, shutil; [shutil.rmtree(p, ignore_errors=True) for p in list(pathlib.Path('.').rglob('__pycache__')) + [pathlib.Path('.pytest_cache')]]; pathlib.Path('.coverage').unlink(missing_ok=True)"
