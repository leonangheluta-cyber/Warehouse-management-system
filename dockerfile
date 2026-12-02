FROM python:3.14-slim
WORKDIR /code
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["uvicorn", "app.gestionale:app", "--host", "0.0.0.0", "--port", "8000"]