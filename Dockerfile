FROM python:3.13-slim

LABEL maintainer="felixonta@gmail.com"

ENV PYTHONUNBUFFERED=1

WORKDIR /project

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app app

RUN useradd --no-create-home andaluh
USER andaluh

CMD ["python", "app/andaluhbot.py"]
