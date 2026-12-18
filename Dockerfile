FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY etl ./etl
COPY scripts ./scripts
COPY tests ./tests
COPY dq ./dq
COPY init ./init
COPY analytics ./analytics
COPY part5 ./part5

ENV PYTHONUNBUFFERED=1
EXPOSE 8000 8501
CMD ["python", "-m", "etl.run", "--load"]