FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd -m -u 10001 visionlabel && mkdir -p /app/data && chown -R visionlabel:visionlabel /app/data
USER visionlabel
ENV VISIONLABEL_DATA=/app/data
EXPOSE 8000
CMD ["sh","-c","python manage.py migrate && python manage.py runserver 0.0.0.0:8000 --noreload"]
