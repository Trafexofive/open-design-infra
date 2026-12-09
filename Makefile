# ======================================================================================
# Makefile - The Master Control Program
# ======================================================================================
# "The distance between thought and action, minimized."

# --- Cosmetics ---
RED     := \033[0;31m
GREEN   := \033[0;32m
YELLOW  := \033[1;33m
BLUE    := \033[0;34m
CYAN    := \033[0;36m
GRAY    := \033[0;90m
BOLD    := \033[1m
NC      := \033[0m

# --- Configuration ---
SHELL := /bin/bash
.SHELLFLAGS := -eu -o pipefail -c

ENV_FILE := infra/env/.dev.env
ENV_TEMPLATE := infra/env/.env.template

-include $(ENV_FILE)
PROJECT_NAME ?= atelier
PORT ?= $(ATELIER_PORT)
PORT := $(if $(PORT),$(PORT),8787)

# --- Stack discovery (substrate-style) ---
# Usage: make <target> [stack[/service]]   e.g. make up full/atelier, make logs full
# STACK= and service= params still work. Last stack is cached in .make.cache.
COMPOSE_BASE_NAME ?= docker-compose
COMPOSE_SEARCH_DIRS ?= infra services
COMPOSE_SEARCH_DEPTH ?= 3
CACHE_FILE := .make.cache

_ALL_GOALS := $(MAKECMDGOALS)
_TARGET := $(firstword $(_ALL_GOALS))
STACK_PATH := $(strip $(wordlist 2,$(words $(_ALL_GOALS)),$(_ALL_GOALS)))

ifneq ($(STACK_PATH),)
    ifneq ($(findstring /,$(STACK_PATH)),)
        override STACK := $(firstword $(subst /, ,$(STACK_PATH)))
        _SECOND_PART := $(word 2,$(subst /, ,$(STACK_PATH)))
        override SERVICE := $(_SECOND_PART)
        _PART_COUNT := $(words $(subst /, ,$(STACK_PATH)))
        ifneq ($(_PART_COUNT),2)
            $(error Invalid path format: $(STACK_PATH) - Use stack/service (max 2 parts))
        endif
    else
        override STACK := $(STACK_PATH)
        override SERVICE :=
    endif
else
    override STACK := $(shell cat $(CACHE_FILE) 2>/dev/null || echo "")
    override SERVICE := $(SERVICE)
endif
ifeq ($(STACK),)
    override STACK := full
endif

define find_compose
$(shell \
    if [ "$(STACK)" = "full" ] && [ -f "infra/docker-compose.yml" ]; then echo "infra/docker-compose.yml"; exit 0; fi; \
    for dir in $(COMPOSE_SEARCH_DIRS); do \
        if [ ! -d "$$dir" ]; then continue; fi; \
        found=$$(find "$$dir" -maxdepth $(COMPOSE_SEARCH_DEPTH) -name "$(COMPOSE_BASE_NAME).$(STACK).yml" 2>/dev/null | head -n1); \
        if [ -n "$$found" ]; then echo "$$found"; exit 0; fi; \
        found=$$(find "$$dir" -maxdepth $(COMPOSE_SEARCH_DEPTH) -name "$(COMPOSE_BASE_NAME).yml" 2>/dev/null | while read f; do \
            parent=$$(basename $$(dirname "$$f")); \
            if [ "$$parent" = "$(STACK)" ]; then echo "$$f"; exit 0; fi; \
        done | head -n1); \
        if [ -n "$$found" ]; then echo "$$found"; exit 0; fi; \
    done)
endef

COMPOSE_FILE = $(find_compose)
COMPOSE_PROJECT := $(PROJECT_NAME)-$(STACK)
COMPOSE := docker compose -f $(COMPOSE_FILE) --env-file $(ENV_FILE) -p $(COMPOSE_PROJECT)

service ?= atelier
SERVICE := $(if $(SERVICE),$(SERVICE),$(service))
SERVICE_FLAG := $(if $(SERVICE),$(SERVICE),)

.PHONY: _cache-stack
_cache-stack:
	@if [ -n "$(STACK)" ]; then echo "$(STACK)" > $(CACHE_FILE); fi

PY ?= python3

.DEFAULT_GOAL := help
.PHONY: help validate-stack web-dev web-build validate-service env-check setup up down restart stop start reboot build rebuild re logs ps status shell health ping errors stats clean fclean run dev test check smoke backup curl-board curl-commands curl-scene curl-gen

# ======================================================================================
# VALIDATION HELPERS
# ======================================================================================

validate-stack:
	@if [ -z "$(COMPOSE_FILE)" ] || [ ! -f "$(COMPOSE_FILE)" ]; then echo -e "$(RED)✖ Stack '$(STACK)' not found$(NC)"; echo -e "$(YELLOW)Available stacks:$(NC)"; { echo full; find infra services -maxdepth 3 -name "docker-compose.*.yml" 2>/dev/null | sed "s/.*docker-compose.//; s/.yml//"; find infra services -maxdepth 3 -name "docker-compose.yml" 2>/dev/null | xargs -r -n1 dirname | xargs -r -n1 basename; } | sort -u | sed "s/^/  - /"; exit 1; fi

validate-service: validate-stack
	@if ! $(COMPOSE) config --services 2>/dev/null | grep -q "^$(service)$$"; then echo -e "$(RED)✖ Service '$(service)' not found$(NC)"; $(COMPOSE) config --services 2>/dev/null | sed 's/^/  - /'; exit 1; fi

env-check:
	@if [ ! -f "$(ENV_FILE)" ]; then echo -e "$(YELLOW)⚠  Environment file not found: $(ENV_FILE)$(NC)"; cp $(ENV_TEMPLATE) $(ENV_FILE); echo -e "$(GREEN)✅ Created $(ENV_FILE) from template — fill in your keys$(NC)"; else echo -e "$(GREEN)✅ Environment file exists: $(ENV_FILE)$(NC)"; fi

setup: env-check
	@echo -e "$(GREEN)✅ Setup complete$(NC)"

# ======================================================================================
# CORE OPERATIONS (Docker)
# ======================================================================================

up: validate-service setup _cache-stack
	@echo -e "$(BLUE)🚀 Starting stack: $(STACK)$(NC)"
	@$(COMPOSE) up -d --build $(SERVICE_FLAG)
	@echo -e "$(GREEN)✅ Stack running$(NC)"

down: validate-stack _cache-stack
	@$(COMPOSE) down --remove-orphans
	@echo -e "$(GREEN)✅ Stack stopped$(NC)"

restart: validate-service _cache-stack _cache-stack
	@$(COMPOSE) restart $(SERVICE_FLAG)

stop: validate-service _cache-stack
	@$(COMPOSE) stop $(SERVICE_FLAG)

start: validate-service _cache-stack
	@$(COMPOSE) start $(SERVICE_FLAG)

reboot:
	@$(MAKE) --no-print-directory down; $(MAKE) --no-print-directory up

# ======================================================================================
# BUILD & REBUILD
# ======================================================================================

build: validate-service _cache-stack
	@$(COMPOSE) build $(SERVICE_FLAG)

rebuild: validate-service _cache-stack _cache-stack
	@$(COMPOSE) build --no-cache $(SERVICE_FLAG)

re: build restart

# ======================================================================================
# MONITORING
# ======================================================================================

logs: validate-service _cache-stack
	@$(COMPOSE) logs -f --tail=100 $(SERVICE_FLAG)

ps status: validate-service _cache-stack
	@$(COMPOSE) ps -a

shell: validate-service
	@$(COMPOSE) exec $(service) sh

health: validate-stack
	@echo -e "$(CYAN)🏥 Health Check:$(NC)"
	@$(COMPOSE) ps

ping:
	@ok=0; fail=0; for url in "http://localhost:$(PORT)/api/config" "http://localhost:$(PORT)/api/board"; do if curl -sS -m 2 -o /dev/null -w '%{http_code}' $$url | grep -qE '^(2|3)'; then printf "  $(GREEN)●$(NC) %s\n" $$url; ok=$$((ok+1)); else printf "  $(RED)●$(NC) %s\n" $$url; fail=$$((fail+1)); fi; done; echo -e "  $(GREEN)$$ok up$(NC), $(RED)$$fail down$(NC)"

errors:
	@$(COMPOSE) logs --no-color --tail=200 $(SERVICE_FLAG) 2>/dev/null | grep -E -i 'error|exception|traceback|failed' | tail -20 || echo "(no recent errors or stack down)"

stats:
	@docker stats --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}" $$(docker ps --filter "label=com.docker.compose.project=$(COMPOSE_PROJECT)" --format '{{.Names}}' 2>/dev/null) 2>/dev/null || true

# ======================================================================================
# CLEANUP
# ======================================================================================

clean: validate-stack
	@$(COMPOSE) down --remove-orphans

fclean: validate-stack
	@echo -e "$(RED)🧹 Full clean (including volumes)$(NC)"; $(COMPOSE) down --volumes --remove-orphans

# ======================================================================================
# LOCAL DEV (bare metal, no Docker)
# ======================================================================================

run dev:
	@echo -e "$(BLUE)▶  atelier on http://127.0.0.1:$(PORT)$(NC)"
	@$(PY) server.py

test:
	@$(PY) -m unittest discover -s tests -v

check:
	@$(PY) -m unittest discover -s tests
	@$(PY) -c "import server"
	@cd web && npm run build >/dev/null 2>&1 && echo "web build OK"

smoke:
	@bash scripts/smoke.sh $(PORT)

web-dev:
	@echo -e "$(BLUE)▶  web on http://localhost:3000 (API: $(PORT))$(NC)"
	@cd web && npm run dev

web-build:
	@cd web && npm run build

backup:
	@mkdir -p backups; tar -C . -czf backups/atelier-data-$$(date +%F-%H%M).tgz data/ 2>/dev/null; echo -e "$(GREEN)✅ backup written$(NC)"

# ======================================================================================
# QUICK API CURLS
# ======================================================================================

curl-board:
	@curl -s http://localhost:$(PORT)/api/board | python3 -m json.tool | head -40

curl-commands:
	@curl -s http://localhost:$(PORT)/api/commands | python3 -c "import json,sys; [print(c['name']) for c in json.load(sys.stdin)['commands']]"

curl-scene:
	@curl -s http://localhost:$(PORT)/api/scene | python3 -m json.tool | head -40

curl-gen:
	@echo -e "$(YELLOW)⚠  This spends image-gen credits$(NC)"; read -p "Continue? [y/N] " -n 1 -r; echo; if [[ $$REPLY =~ ^[Yy]$$ ]]; then curl -s http://localhost:$(PORT)/api/gen -H 'Content-Type: application/json' -d '{"prompt":"a boxy jacket flat","n":1}'; fi

# ======================================================================================
# HELP
# ======================================================================================

help:
	@echo -e "$(BLUE)========================================================================="
	@echo -e " Makefile - The Master Control Program"
	@echo -e "=========================================================================$(NC)"
	@echo -e "$(CYAN)\"The distance between thought and action, minimized.\"$(NC)"
	@echo ""
	@echo -e "$(YELLOW)Usage: make [target] [STACK=<name>] [service=<name>]$(NC)"
	@echo ""
	@echo -e "$(GREEN)Docker:$(NC)  setup env-check | up down restart stop start reboot | build rebuild re | logs ps health ping errors stats | shell | clean fclean"
	@echo -e "$(GREEN)Local:$(NC)   run (bare metal server) | test | check | smoke | backup"
	@echo -e "$(GREEN)API:$(NC)     curl-board curl-commands curl-scene curl-gen (spends!)"
	@echo ""
	@echo -e "$(YELLOW)Examples:$(NC)"
	@echo "  make setup && make up"
	@echo "  make run                       # bare metal, no Docker"
	@echo "  make logs service=atelier"
	@echo "  make ping"
	@echo "  make up full/atelier             # substrate-style stack/service"

# ======================================================================================
# DUMMY TARGET (prevents "No rule to make target" errors for stack/service paths)
# ======================================================================================

%:
	@if [ "$@" != "$(STACK)" ] && [ "$@" != "$(STACK)/$(SERVICE)" ] && [ "$@" != "$(SERVICE)" ]; then echo -e "$(RED)✖ No such target: $@$(NC)"; echo -e "$(YELLOW)Usage: make <target> [stack[/service]] — run make help$(NC)"; exit 1; fi
