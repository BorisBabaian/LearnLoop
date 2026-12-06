# Приёмка проекта на втором компьютере (П0) — 6 декабря 2026

Цель шага: убедиться, что LearnLoop из `main` вместе с отдельным runtime pack
запускается на другой машине без помощи автора и без обучения, test и Ollama.
Все решения ниже — синтетические QA-данные, не оценка реальных студентов.

## Среда

| Параметр | Значение |
|---|---|
| ОС | macOS 15.7.4 (24G517), arm64, Apple M2 |
| RAM / свободный диск | 8 GiB / ~300 GiB |
| Git / Node | 2.46.1 / 23.11.0 |
| Системный Python 3.12 | 3.12.6 (python.org framework) — **не подходит** для артефакта |
| Python проекта | CPython 3.12.0, изолированная сборка `uv python install 3.12.0 --no-bin` |
| Ветка | `codex/teammate-onboarding` от `main` @ 7ff35e7 |

Примечание: RAM 8 GiB — вдвое меньше, чем у машины автора (16 GiB). Qwen2.5-7B Q4_K_M
(~4.7 GB весов) здесь не проверялась; её работоспособность на 8 GiB не подтверждена.

## Главная проблема переносимости и как она решена

Артефакт `local-ml-v1` хранит точные `runtime_versions`, включая `python: 3.12.0`.
`load_trusted` сравнивает их строго, поэтому на обычном Python 3.12.6 модель
откажется загружаться («Artifact runtime versions differ»). Проверку не ослабляли.

Решение: отдельный интерпретатор CPython 3.12.0 через `uv` (флаг `--no-bin` — без
изменения PATH и глобальных настроек), на нём создаётся `.venv` проекта.

**Вывод для П2 (переносимая поставка):** у любого участника с другим patch-релизом
Python будет та же ошибка. Инструкцию в START_HERE/README нужно дополнить этим
шагом или выбрать иной способ поставки (см. П2). Windows/Linux не проверялись.

## Выполненные команды (из корня checkout)

```bash
uv python install 3.12.0 --no-bin
"$(uv python find 3.12.0)" -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pip install --no-build-isolation --no-deps -e .
.venv/bin/python -m pip check
```

Runtime pack `LearnLoop-local-ml-v1.zip`:

- SHA-256 совпал с `runtime_model_manifest.json`
  (`2d6cfc41…8cd2`, 979 088 байт).
- 7 файлов, все пути относительные внутри `artifacts/`, без `..` и симлинков.
- Распакован сначала во временную папку, затем скопирован в пустой `artifacts/`
  (существующего `registry.json` не было — перезаписывать нечего).

## Результаты проверок

| Проверка | Результат |
|---|---|
| `pip check` | No broken requirements |
| `python -m learnloop doctor` | ok, Python 3.12.0, venv ok |
| `load_trusted('local-ml-v1')` selected + dummy | Model verified |
| `python -m pytest -q` | **256 passed**, 3 известных warning (как у автора) |
| `node --test tests/frontend_api.mjs tests/frontend_cabinet.mjs` | **5 passed** |
| `GET /health` | `model_ready: true`, `manual_review_ready: true`, `application_ready: false` |

Живой прогон кабинета: Uvicorn на 127.0.0.1:8000, один worker,
`LEARNLOOP_DATABASE_PATH=data/local/qa/handoff_qa.sqlite3` (отдельная QA-база,
игнорируется Git; пользовательская база `data/local/reviews.sqlite3` не открывалась).

1. «Добавить учебный пример» → `synthetic-example-001`.
2. Анализ local_ml → настоящая подсказка модели: Position 4, Reasoning 1,
   Evidence 2, итог Pass; цитат нет («Локальная ML не предоставляет цитаты»).
3. Псевдоним `qa_handoff`, перенос баллов, собственный синтетический feedback,
   «Сохранить черновик» → ревизия 1.
4. Перезагрузка страницы → баллы и feedback восстановлены с сервера.
5. Подтверждение + «Утвердить решение» → «Решение утверждено: Pass. Ревизия 2»,
   форма только для чтения.
6. Перезапуск сервера → `/api/analytics/summary`: 1 работа, 1 запуск local_ml
   succeeded, 1 finalized review, 0 исправлений.

**Критерий П0 выполнен на этой машине:** кабинет открыт, получен настоящий
local_ml-результат, решение сохранено и пережило перезапуск — без обучения,
без test, без Ollama и без API-ключа. Clean-machine gate HW6 в целом **не закрыт**:
понадобился дополнительный шаг с Python 3.12.0, которого нет в инструкции.

## Найденные проблемы (не исправлялись в П0)

1. **Фантомные legacy-сессии в аналитике (важно для П1).** `RunStore._draft`
   при каждом новом запуске создаёт пустой черновик v5 и через `legacy_revision`
   зеркалит его в `review_sessions` с `origin='legacy_drafts'`. В чистой базе после
   одного запуска сводка показывает `legacy_sessions_excluded_from_comparison: 1`,
   хотя legacy-данных нет. Директорский экран покажет неверный знаменатель.
   Файлы: `src/learnloop/run_store.py` (`_draft`), `src/learnloop/catalog_migration.py`
   (`legacy_revision`), `src/learnloop/workflow_store.py` (`summary`).
2. **Устаревшее сообщение doctor:** «teacher website and final demo not implemented»
   (`src/learnloop/cli.py:189`), хотя кабинет уже есть. Исправить вместе с П2.
3. **Ссылка только с `?review=`** (без `submission=`) открывает стартовый экран
   вместо проверки. Мелочь для П3.
4. **Язык интерфейса — русский**, а слайды/демо Demo Day — на английском.
   Нужно решение команды до П11 (перевод UI или объяснение на демо).
5. На 8 GiB RAM запуск Qwen 7B не проверен; для П3/П11 нужна отдельная проверка
   либо демонстрация LLM-режима на машине автора.

## Что не делалось

Ollama и LLM-веса не скачивались; test и исходный датасет не открывались;
обучение не запускалось; коммитов и push нет.
