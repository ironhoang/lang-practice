FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# proto/ nằm trong chính repo này — không phụ thuộc folder cha
COPY proto/ /proto/
RUN mkdir -p proto_gen && \
    python -m grpc_tools.protoc \
        -I/proto \
        --python_out=proto_gen \
        --grpc_python_out=proto_gen \
        auth.proto user.proto && \
    touch proto_gen/__init__.py

COPY . .

ENV PYTHONPATH=/app/proto_gen

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
