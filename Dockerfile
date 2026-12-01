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

# O limite de uso é por IP. Atrás do proxy da hospedagem, defina FORWARDED_ALLOW_IPS com o IP
# ou a faixa (CIDR) desse proxy, e só dele: confiar em qualquer um ('*') deixa qualquer pessoa
# inventar o próprio IP no cabeçalho X-Forwarded-For e driblar o limite.
ENV FORWARDED_ALLOW_IPS=127.0.0.1
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips=\"$FORWARDED_ALLOW_IPS\""]
