FROM python:3.12-slim

WORKDIR /app

COPY Test_1/requirements.txt /app/Test_1/requirements.txt
RUN pip install --no-cache-dir -r /app/Test_1/requirements.txt python-dotenv google-genai

COPY Test_1 /app/Test_1
COPY Test_2 /app/Test_2
COPY Test_3 /app/Test_3

CMD ["python", "Test_3/main.py"]
