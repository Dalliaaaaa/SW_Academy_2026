# oni 추천 서버 (FastAPI)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY requirements.txt .
# gdown: 리뷰 본문 원본(구글 드라이브)을 처음 켤 때 받기
RUN pip install -r requirements.txt gdown

COPY . .
RUN chmod +x docker-entrypoint.sh && mkdir -p /app/var /app/data/raw

EXPOSE 8000
ENTRYPOINT ["./docker-entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
