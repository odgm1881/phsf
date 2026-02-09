# Pipelined HTTP Server

Асинхронный HTTP-сервер на Python с поддержкой HTTP pipelining, построенный на базе asyncio.

## Возможности

- **HTTP Pipelining** - поддержка множественных HTTP-запросов в одном TCP-соединении
- **Асинхронная обработка** - использование asyncio для эффективной работы с множеством клиентов
- **Маршрутизация** - гибкая система роутинга с поддержкой параметров пути
- **Управление таймаутами** - настраиваемые таймауты для различных операций
- **Ограничение запросов** - контроль количества запросов от одного клиента
- **Легковесный** - минималистичная реализация без внешних зависимостей

## Требования

- Python 3.13+
- asyncio (встроенная библиотека)

## Установка

1. Клонируйте репозиторий:
```bash
git clone https://github.com/your-username/pipelined-http-server.git
cd pipelined-http-server
```

2. Убедитесь, что у вас установлен Python 3.13 или выше:
```bash
python --version
```

## Быстрый старт

Создайте простой HTTP-сервер:

```python
import asyncio
from phs.model.http import Request, Router, ClientTimeouts
from phs.infrastructure.server import Server

# Определите обработчики запросов
async def hello_world(request: Request):
    return {"Hello": "World!"}

async def get_user(request: Request):
    user_id = request.path_params["id"]
    return {"user_id": user_id}

# Настройте маршруты
routers = [
    Router("/hello", method="GET", endpoint=hello_world),
    Router("/users/{id}", method="GET", endpoint=get_user),
]

# Создайте и запустите сервер
server = Server(
    localhost="127.0.0.1",
    port=8080,
    routers=routers,
    limit_requests_client=100,
    max_body_size_request=10_000_000,
    client_timeouts=ClientTimeouts(
        time_conn=60,
        max_time_conn=300,
        read_timeout=40,
        write_timeout=60,
        worker_timeout=100,
        queue_timeout=60,
    ),
)

asyncio.run(server.main())
```

Запустите сервер:
```bash
python main.py
```

## Тестирование

В директории `test_clients` находятся тестовые клиенты для проверки функциональности pipelining:

```bash
python test_clients/test_pipeline_01.py
python test_clients/test_pipeline_02.py
```

## Структура проекта

```
pipelined-http-server/
├── phs/
│   ├── infrastructure/
│   │   ├── server.py          # Основной класс сервера
│   │   ├── scheduler.py       # Планировщик обработки запросов
│   │   ├── worker.py          # Обработчик запросов
│   │   ├── reader.py          # Чтение данных от клиента
│   │   ├── writer.py          # Отправка данных клиенту
│   │   ├── http_formater.py   # Форматирование HTTP сообщений
│   │   └── exceptions.py      # Исключения
│   └── model/
│       ├── http.py            # HTTP модели (Request, Response, Router)
│       └── protocols.py       # Протоколы для типизации
├── test_clients/              # Тестовые клиенты
├── main.py                    # Пример использования
└── README.md
```

## Настройка сервера

### Параметры Server

- `localhost` - IP-адрес для прослушивания (по умолчанию "127.0.0.1")
- `port` - Порт для прослушивания (по умолчанию 8080)
- `routers` - Список маршрутов (Router объекты)
- `limit_requests_client` - Максимальное количество запросов от одного клиента
- `max_body_size_request` - Максимальный размер тела запроса в байтах
- `client_timeouts` - Настройки таймаутов

### Параметры ClientTimeouts

- `time_conn` - Максимальное время при попытке чтения данных после подключения (секунды)
- `max_time_conn` - Максимальное время соединения (секунды)
- `read_timeout` - Таймаут чтения после получения неполных данных (секунды)
- `write_timeout` - Таймаут записи данных клиенту (секунды)
- `worker_timeout` - Таймаут обработки запроса (секунды)
- `queue_timeout` - Таймаут постановки в очередь (секунды)

## Создание маршрутов

Маршруты определяются с помощью класса `Router`:

```python
Router(
    url_pattern="/api/items/{id}",  # URL-паттерн с параметрами
    method="GET",                    # HTTP метод
    endpoint=handler_function        # Асинхронная функция-обработчик
)
```

Функция-обработчик получает объект `Request` и может возвращать:
- Словарь (будет сериализован в JSON)
- Строку
- Любой сериализуемый объект

## Работа с запросами

Объект `Request` содержит:

```python
@dataclass
class Request:
    method: str              # HTTP метод
    url: str                 # URL запроса
    query: dict | None       # Query параметры
    path_params: dict | None # Параметры из URL
    content_length: int      # Длина тела
    content_type: str        # Тип контента
    body: Any | None         # Тело запроса
```

## HTTP Pipelining

Сервер поддерживает HTTP pipelining - клиент может отправлять несколько запросов без ожидания ответов на предыдущие. Это значительно повышает производительность при множественных запросах.

Пример:
```
GET /hello HTTP/1.1
Host: localhost

GET /users/123 HTTP/1.1
Host: localhost

GET /users/456 HTTP/1.1
Host: localhost
```

Все три запроса будут обработаны в рамках одного TCP-соединения.

## Особенности реализации

- **Асинхронность** - все операции I/O выполняются асинхронно
- **Очередь запросов** - запросы обрабатываются через очередь для контроля нагрузки
- **Управление соединениями** - поддержка keep-alive и автоматическое закрытие простаивающих соединений
- **Обработка ошибок** - корректная обработка некорректных запросов и таймаутов

## Лицензия

MIT License

## Автор

Ваше имя

## Вклад в проект

Приветствуются pull requests. Для серьезных изменений, пожалуйста, сначала откройте issue для обсуждения предлагаемых изменений.
# pipelined-http-server
