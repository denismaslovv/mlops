# MLOps-HW

Домашние задания по дисциплине MLOps.

Студент: Маслов Денис

## Домашние задания

| № | Тема | Статус |
|---|---|---|
| 1 | Python Project Setup | ✅ Выполнено |
| 2 | Git Branching | ✅ Выполнено |
| 3 | Data Version Control (DVC) | ✅ Выполнено |
| 4 | [ML-пайплайн и тестирование](ml/hw04.md) | ✅ Выполнено |
| 5 | [MLflow](ml/hw05.md) | ✅ Выполнено |
| 6 | [DVC Experiments и профилирование](ml/hw06.md) | ✅ Выполнено |
| 7 | [Model Registry и ONNX](ml/hw07.md) | ✅ Выполнено |
| 8 | [Docker](ml/hw08.md) | ✅ Выполнено |
| 9 | [Docker Compose](ml/hw09.md) | ✅ Выполнено |
| 10 | [Kubernetes: Deployment и Service](ml/hw10.md) | ✅ Выполнено |
| 11 | [Kubernetes: конфигурация и хранилище](ml/hw11.md) | ✅ Выполнено |
| 12 | [Kubernetes: проверка конфигурации](ml/hw12.md) | ✅ Выполнено |
| 13 | [CI/CD](ml/hw13.md) | ✅ Настроено; CI после push |
| 14 | [Helm](ml/hw14.md) | ✅ Выполнено |
| 15 | [Apache Airflow](ml/hw15.md) | ✅ Выполнено |

## Установка

Python 3.12+ и [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/denismaslovv/mlops.git
cd mlops
uv sync
```

ДЗ 4–15 используют отдельный проект в `ml/`:

```bash
cd ml
uv sync
```

## ДЗ 1 — Python Project Setup

Настроены uv, Ruff и ty.

## ДЗ 2 — Git Branching

Работа с ветками, коммитами и Pull Requests.

## ДЗ 3 — DVC

Пайплайн для расчёта количества вещества по массе и молярной массе: `generate_data → calculate → summarize`. Результаты сохраняются в `data/results.csv` и `reports/summary.json`. Для данных настроен локальный DVC remote `localstorage`.

```bash
uv run dvc repro
uv run dvc dag
uv run dvc status
uv run dvc metrics show
```

Проверено восстановление данных из кеша и remote (`dvc push`, `dvc pull`, `dvc checkout`).

## ДЗ 4 — ML-пайплайн и тестирование

Регрессия на синтетических данных с тремя признаками. MLP 3 → 16 → 1, Adam, MSE. Добавлены unit-, integration- и e2e-тесты. На итоговой ветке прошли 10 тестов (в том числе тест API из ДЗ 8), покрытие `pipeline.py` — 98,63% при требуемых 85%.

## ДЗ 5 — MLflow

Проведены четыре эксперимента по 40 эпох с разными learning rate и шириной скрытого слоя. Параметры, метрики и модели сохранены в MLflow. Лучший RMSE — 0,057562 (`lr=0.02`, `width=16`).

## ДЗ 6 — DVC Experiments и профилирование

Параметры обучения вынесены в `params.yaml`, добавлены стадии обучения и профилирования. Три эксперимента выполнены через очередь DVC. Лучший RMSE — 0,046287 при ширине слоя 32. Для базового прогона время профилирования — 4,46 с, максимальный измеренный RSS — 378,72 MiB.

## ДЗ 7 — Model Registry и ONNX

Зарегистрированы две версии модели с RMSE 0,672533 и 0,057562. Alias `champion` назначен второй версии. Проверены экспорт в ONNX и предсказания через Registry на CPU.

## ДЗ 8 — Docker

Обучение и инференс разделены на два образа: 1,67 ГБ и 420 МБ соответственно. Модель передаётся через Volume, сервисный образ не содержит PyTorch. Проверены API и кеширование зависимостей: повторная сборка заняла 4,5 и 0,8 с.

## ДЗ 9 — Docker Compose

Сервис запускается после завершения обучения и получает модель из общего Volume. Проверены `/health`, `/predict`, статус `healthy` и запуск reloader в режиме разработки.

## ДЗ 10 — Kubernetes

Развёрнуты Deployment с тремя репликами и ClusterIP Service. При обновлении v1 → v2 выполнено 150 HTTP-запросов без ошибок. Проверены откат на v1 и масштабирование до четырёх реплик.

## ДЗ 11 — Kubernetes: конфигурация и хранилище

Настроены ConfigMap, Secret, PVC, ResourceQuota и LimitRange. Запрос без ключа возвращает 401, с ключом — 200, превышение размера батча — 422. Модель сохранилась после пересоздания Pod. Квота не позволила создать пятую реплику.

## ДЗ 12 — Kubernetes: проверка конфигурации

Автоматическая проверка ConfigMap, Secret, PVC и квот из ДЗ 11 в отдельном namespace. Повторная проверка: HTTP 401/200, лимит батча — 422, PVC Bound, SHA-256 модели сохранился; квота ограничила реплики до 4.

## ДЗ 13 — CI/CD

GitHub Actions: тесты с coverage, проверка Compose и сборка образа инференса. Локально: 12 тестов, покрытие 98.63%, сборка serving-образа прошла. GitHub Actions — после push.

## ДЗ 14 — Helm

Helm-чарт inference-сервиса с values, PVC, ConfigMap и внешним Secret; install, upgrade и rollback. Helm lint, install, upgrade и rollback прошли; реплики 2 → 1 → 2, версия helm-v2 → helm-test → helm-v2.

## ДЗ 15 — Apache Airflow

ETL через TaskFlow API: FileSensor, очистка CSV, расчёт количества вещества и запись результатов. DAG chem_etl: success, четыре задачи success. Из 6 строк осталось 4; суммарное количество вещества 2.75 моль.
