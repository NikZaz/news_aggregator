# БИНФ · новостной портал

БИНФ объединяет новости из RSS и материалы читателей. Читатель находит статью по теме и откладывает её в закладки. Автор отправляет текст в редакцию и видит решение в профиле. Редактор проверяет заявку перед публикацией.

**Python 3.12 · Django 5.2 · SQLite / PostgreSQL · Celery · Redis · Docker Compose**

[Демо за несколько минут](#запуск-демо) · [Публикация](#путь-статьи) · [Импорт RSS](#импорт-новостей) · [Тесты](#проверка)

![Главная страница БИНФ с подборкой новостей, поиском и рубриками](docs/screenshots/feed.jpg)

Снимки сделаны в работающем приложении. Тексты, имена пользователей и ситуации в демонстрационной подборке вымышлены.

## Чтение

В ленте восемь рубрик. Поиск проверяет заголовок и текст, понимает кириллицу в любом регистре и сохраняет условия при переходе между страницами. У загруженной новости есть ссылка на первоисточник. В профиле доступны личные закладки.

<table>
<tr>
<td width="72%" valign="top">
<strong>Страница статьи</strong>
<p>Дата, рубрика и источник находятся рядом с заголовком. Кнопка «В закладки» сохраняет материал в аккаунте.</p>
<a href="docs/screenshots/article.jpg"><img src="docs/screenshots/article.jpg" alt="Страница статьи об устройстве запуска ракеты"></a>
</td>
<td width="28%" valign="top">
<strong>Лента на телефоне</strong>
<p>Рубрики можно прокручивать по горизонтали.</p>
<a href="docs/screenshots/news-mobile.jpg"><img src="docs/screenshots/news-mobile.jpg" alt="Мобильная лента с поиском и рубриками"></a>
</td>
</tr>
</table>

## Путь статьи

| Этап | Что происходит |
| --- | --- |
| **Автор** | Входит в профиль, выбирает рубрику, добавляет заголовок, текст и при желании HTTPS-ссылку на обложку. |
| **Редакция** | Видит неопубликованные заявки. Решение принимает суперпользователь. Для отказа нужно указать причину. |
| **После проверки** | При одобрении статья появляется в ленте, а в профиле автора открывается ссылка на неё. Комментарий к отказу виден автору в профиле. |

| Отправка новости | Проверка редактором |
| --- | --- |
| [![Форма с заголовком, рубрикой и текстом](docs/screenshots/submit.jpg)](docs/screenshots/submit.jpg) | [![Очередь проверки с действиями публикации и отказа](docs/screenshots/moderate.jpg)](docs/screenshots/moderate.jpg) |

При одобрении сервер меняет статус заявки и создаёт статью в одной транзакции. Повторная отправка того же решения не создаёт дубликат.

## Запуск демо

Команды для macOS и Linux выполняются из корня репозитория. Нужен Python 3.12. После установки зависимостей демонстрационная лента работает локально без внешних источников.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
cd news_aggregator
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8000
```

Откройте [127.0.0.1:8000](http://127.0.0.1:8000/). Команда `seed_demo` добавляет 11 материалов с локальными фотографиями. Повторный запуск сохраняет существующие записи. Для пустой базы пропустите этот шаг. В Windows для активации окружения используйте `.venv\Scripts\Activate.ps1` в PowerShell.

**Как проверить модерацию**

1. Зарегистрируйтесь и нажмите «Предложить новость». Отправьте текст и откройте «Мои заявки».
2. В другом терминале активируйте окружение, перейдите в каталог с `manage.py` и выполните `python manage.py createsuperuser`.
3. В приватном окне войдите под созданной учётной записью. Откройте профиль и раздел «На проверке».
4. Опубликуйте новость или укажите причину отказа. Обновите профиль автора в первом окне.

## Импорт новостей

Из каталога с `manage.py` запустите один из вариантов.

```bash
python manage.py import_news --limit 10
python manage.py import_news --source bbc --limit 5
```

Поддерживаются [РИА Новости](https://ria.ru/export/rss2/archive/index.xml) (`ria`), [Lenta.ru](https://lenta.ru/rss/news) (`lenta`) и [BBC News](https://feeds.bbci.co.uk/russian/rss.xml) (`bbc`). Лимит действует на каждый источник отдельно.

Сервер сохраняет заголовок, дату, ссылку и доступные в RSS анонс и изображение. Некоторые источники передают только заголовок и ссылку. За полным текстом читатель переходит к издателю. Уже известные URL пропускаются. Перед публичным использованием проверьте условия конкретных источников.

### PostgreSQL и фоновое обновление

В простом локальном режиме используется SQLite. Если база уже существует, сделайте резервную копию и укажите её параметры `POSTGRES_*` **до** выполнения миграций. Настройки считываются из окружения или из `news_aggregator/.env`. Смотрите [пример настроек](news_aggregator/.env.example).

Для запуска через Compose подготовьте `.env` рядом с [docker-compose.yml](news_aggregator/docker-compose.yml). Задайте уникальные `SECRET_KEY` и `POSTGRES_PASSWORD`. Для генерации каждого значения отдельно можно выполнить `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Храните их вне Git.

```bash
docker compose up --build -d
docker compose exec web python manage.py seed_demo
docker compose exec web python manage.py createsuperuser
```

Compose запускает отдельную базу PostgreSQL на именованном томе, Redis, миграции, веб-сервер, worker и beat. Планировщик ставит задания для трёх источников на 0-й, 5-й и 10-й минутах каждого часа. Для остановки используйте `docker compose down`. Конфигурация предназначена для локальной разработки.

### Проверка

Из каталога с `manage.py` выполните следующие команды.

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

[Тесты](news_aggregator/news/tests.py) охватывают права доступа, поиск, пагинацию, личные закладки, повторную модерацию, откат при ошибке и обработку RSS. Сетевые ответы в тестах подменяются. [Импорт](news_aggregator/news/feeds.py), [формы](news_aggregator/news/forms.py) и [логика публикации](news_aggregator/news/views.py) вынесены в отдельные модули.

### Материалы

Фотографии в демонстрационной ленте используются по [лицензии Unsplash](https://unsplash.com/license). [Источники обложек](docs/credits.md) и [лицензия Golos Text](news_aggregator/news/static/fonts/LICENSE) находятся в репозитории.

<details>
<summary>English overview</summary>

BINF is a Django news portal for readers, contributors and editors. Search across eight sections, bookmark stories privately, or submit an article for review. A moderator can publish it once or return feedback to its author. Use the setup commands above to load eleven local demo stories. RSS ingestion runs on demand or on a Celery schedule with Redis and PostgreSQL.
</details>
