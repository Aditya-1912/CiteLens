FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt requirements-api.txt ./
RUN --mount=type=secret,id=proxy_ca \
    if [ -f /run/secrets/proxy_ca ]; then export PIP_CERT=/run/secrets/proxy_ca; fi && \
    python -m pip install --no-cache-dir -r requirements-api.txt
RUN useradd --create-home --uid 10001 reader && mkdir .models && chown reader .models
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
COPY --chown=reader:reader app.py ./
COPY --chown=reader:reader src/ src/
COPY --chown=reader:reader configs/ configs/
COPY --chown=reader:reader results/ results/
COPY --chown=reader:reader data/eval/questions.jsonl data/eval/
COPY --chown=reader:reader .streamlit/ .streamlit/
USER reader
EXPOSE 8501
CMD ["python","-m","streamlit","run","app.py","--server.address=0.0.0.0","--server.port=8501"]
