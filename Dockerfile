FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir ".[serve]"

ENV STRANDS_VIZ_DIR=/data
EXPOSE 8765
CMD ["strands-viz", "serve", "--host", "0.0.0.0", "--port", "8765"]
