FROM python:3.11-slim
WORKDIR /app
COPY requirements*.txt ./
RUN pip install --no-cache-dir -r requirements-dashboard.txt && useradd -u 10001 -m whale && mkdir /data && chown whale:whale /data
COPY --chown=whale:whale . .
USER whale
ENV WHALE_DATA_DIR=/data PYTHONUNBUFFERED=1
CMD ["streamlit","run","dashboard.py","--server.address=0.0.0.0","--server.port=8501","--server.headless=true"]
