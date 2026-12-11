# GameStore

## О проекте

GameStore — веб-приложение онлайн-магазина компьютерных игр.

Проект предоставляет каталог видеоигр, регистрацию и авторизацию пользователей, а также возможность публикации новых игр пользователями с ролью publisher.

Проект разработан в рамках дисциплин Технологии Интернет и WEB-программирования и Введение в системы баз данных.

## Технологии

**Frontend:**
- React
- Vite
- JavaScript
- CSS
- Nginx

**Backend:**
- Python
- FastAPI
- SQLAlchemy 2.x ORM
- Pydantic
- JWT

**Database:**
- PostgreSQL
- Alembic
- pgAdmin

**DevOps:**
- Docker
- Docker Compose
- GitHub Actions
- GitHub Container Registry (GHCR)

## Документация

### Web Development
- [Архитектура приложения](docs/documentation-web/Architecture.md)
- [API Documentation](docs/documentation-web/API-documentation.md)
- [Application Architecture Diagram](docs/documentation-web/architecture/app-architecture.txt)
- [CI/CD Diagram](docs/documentation-web/architecture/ci-cd-diagram.txt)
- [Deployment Architecture](docs/documentation-web/architecture/deployment-architecture.txt)
- [User Flows](docs/documentation-web/user-flows/)

### SQL
- [Описание базы данных](docs/documentation-sql/documentation.xml)
- [DTD Schema](docs/documentation-sql/documentation.dtd)
- [ER Diagram](docs/documentation-sql/ER-diagram/ER-diagram-gamestore.png)

## Запуск приложения

Для запуска всего приложения используется Docker Compose.

Из корневой директории проекта:

```
docker compose --env-file .env.docker -f docker-compose-with-init.yml up -d --build
```

Перед запуском необходимо настроить файл `.env.docker`.

## Адреса сервисов

- Frontend: http://localhost:5173
- Backend: http://localhost:8080
- API Documentation: http://localhost:8080/docs
- API ReDoc: http://localhost:8080/redoc
- pgAdmin: http://localhost:5050

## Тестирование

Frontend: Vitest и React Testing Library.

Backend: pytest.

Для Backend-тестов используется отдельная тестовая база данных gamestore_test.
