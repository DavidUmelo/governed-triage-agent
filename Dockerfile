FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY adapters ./adapters
COPY fake_llm ./fake_llm
COPY llm_client ./llm_client
COPY telemetry ./telemetry
COPY agent.py .

RUN useradd --system --uid 10001 --create-home --shell /usr/sbin/nologin app \
    && mkdir -p /app/traces \
    && chown -R app:app /app

USER app

ENTRYPOINT ["python", "agent.py"]
