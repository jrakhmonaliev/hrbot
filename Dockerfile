FROM python:3.12-slim

WORKDIR /app

# Install uv for fast, deterministic dependency installation
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY . .

RUN mkdir -p /app/data/voices

ENV WEB_HOST=0.0.0.0
ENV PORT=8000

EXPOSE 8000

CMD ["uv", "run", "--no-dev", "python", "main.py"]
