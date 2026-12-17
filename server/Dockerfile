FROM python:3.12-slim
WORKDIR /srv
ARG INSTALL_TEST_DEPS=0
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && if [ "$INSTALL_TEST_DEPS" = "1" ]; then pip install --no-cache-dir -r requirements-dev.txt; fi
COPY alembic.ini ./
COPY migrations ./migrations
COPY sql ./sql
COPY scripts ./scripts
COPY app ./app
COPY tests ./tests
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
