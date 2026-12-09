PY ?= python3
IMAGE ?= atelier
PORT ?= 8787

.RECIPEPREFIX = >

.PHONY: run test check venv clean backup docker-build docker-up docker-down

run:
> $(PY) server.py

test:
> $(PY) -m unittest discover -s tests -v

check:
> $(PY) -m unittest discover -s tests
> $(PY) -c "import server"

venv:
> $(PY) -m venv .venv
> @echo "source .venv/bin/activate"

clean:
> find . -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true

backup:
> mkdir -p backups
> tar -C . -czf backups/atelier-data-$$(date +%F-%H%M).tgz data/

docker-build:
> docker build -t $(IMAGE) .

docker-up:
> docker compose up -d --build

docker-down:
> docker compose down
