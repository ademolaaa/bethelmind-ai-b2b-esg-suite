FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir mcp httpx
COPY server.py .
CMD ["python", "server.py"]
