FROM python:3.12-slim
WORKDIR /app
COPY server.py .
COPY fixtures ./fixtures
RUN useradd --no-create-home --shell /usr/sbin/nologin app
USER app
EXPOSE 8080
CMD ["python", "server.py"]
