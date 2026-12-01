FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY motor ./motor
COPY app ./app
RUN pip install . && useradd --create-home --uid 10001 anti

USER anti
EXPOSE 8000

# --proxy-headers: o limite de uso por pessoa usa o IP real de quem acessa, mesmo atrás do
# proxy do serviço de hospedagem.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
