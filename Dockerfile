FROM python:3.12-slim

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY . .

RUN mkdir -p /app/data/voices /app/data/photos

ENV WEB_HOST=0.0.0.0

EXPOSE 8080

CMD ["uv", "run", "--no-dev", "python", "main.py"]
