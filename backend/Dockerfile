FROM python:3.12-slim
WORKDIR /srv/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt anthropic
COPY backend/ .
COPY ml/models /srv/ml/models
ENV ML_MODEL_PATH=/srv/ml/models/anomaly_model.joblib
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
