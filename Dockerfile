FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-noto-core fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY app.py .
RUN pip install --no-cache-dir flask==3.0.3
ENV PORT=10000
EXPOSE 10000
CMD ["python", "app.py"]
