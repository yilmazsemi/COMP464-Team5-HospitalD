FROM python:3.10-slim

WORKDIR /app

COPY . .

RUN pip install --no-cache-dir zeep psycopg2-binary

CMD ["python", "main.py"]
