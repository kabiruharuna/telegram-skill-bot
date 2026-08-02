FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Render free tier needs a web service; expose a port and run a tiny health server
EXPOSE 8000

CMD ["sh", "-c", "python -m http.server 8000 & python bot.py"]