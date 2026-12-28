FROM python:3.12-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY prometheus_http_sd.py .

EXPOSE 80

CMD ["python", "prometheus_http_sd.py"]
