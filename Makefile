PY ?= python3
CONF ?= q2openstats.conf
export PYTHONPATH := src

.PHONY: help test doctor run build report snapshot web systemd nginx clean

help:
	@grep -E '^[a-z]+:.*?## ' Makefile | sed 's/:.*## /  /'

test: ## юнит + интеграционные тесты (Python) и тесты фронта (Node)
	$(PY) -W ignore::ResourceWarning -m unittest discover -s tests
	@$(PY) tests/make_api_fixtures.py >/dev/null
	@if command -v node >/dev/null; then \
	  node tests/js/test_i18n.js && node tests/js/test_search.js && node tests/js/test_weapons.js; \
	else echo "(node не найден — тесты SPA пропущены)"; fi

doctor: ## диагностика источников и БД
	$(PY) -m q2openstats -c $(CONF) doctor

run: ## полный цикл ingest + build (с дебаунсом)
	$(PY) -m q2openstats -c $(CONF) run

build: ## только пересборка api/*.json
	$(PY) -m q2openstats -c $(CONF) build --full

report: ## markdown-отчёт по истории
	$(PY) -m q2openstats -c $(CONF) report

snapshot: ## снимки логов в data_dir/snapshots
	$(PY) -m q2openstats -c $(CONF) snapshot

web: ## скопировать SPA в web_dir
	$(PY) -m q2openstats -c $(CONF) install-web

systemd: ## напечатать юниты (--write для установки, через sudo)
	$(PY) -m q2openstats -c $(CONF) systemd

nginx: ## напечатать vhost для nginx
	$(PY) -m q2openstats -c $(CONF) nginx

clean:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
