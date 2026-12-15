FROM python:3.12-slim

# فونت‌های مورد نیاز برای رسم فارسی در نمودار و پوستر
RUN apt-get update && apt-get install -y --no-install-recommends \
        fonts-dejavu-core libraqm0 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# دیتابیس روی این مسیر سوار می‌شود تا با بازسازی کانتینر پاک نشود
ENV DB_PATH=/data/hokm.db
VOLUME ["/data"]

CMD ["python", "-u", "bot.py"]
