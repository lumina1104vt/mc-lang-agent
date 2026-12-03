FROM docker.io/library/python:3.13-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 預先下載 Chroma 預設的 embedding 模型（all-MiniLM-L6-v2），執行時就不用連網
RUN python -c "from chromadb.utils.embedding_functions import DefaultEmbeddingFunction as D; D()(['warmup'])"

COPY src/ ./src/
COPY data/ ./data/
COPY documents/test-cases.json documents/hw3-cases.json documents/nonvanilla-cases.json ./documents/

ENV PYTHONPATH=/app/src \
    PYTHONUNBUFFERED=1 \
    TERM=xterm-256color \
    OUTPUT_DIR=/app/output \
    ASSETS_DIR=/app/assets \
    INDEX_DIR=/app/index

# /app/input  ：要翻譯的語言檔、jar 或模組包資料夾（唯讀掛入即可）
# /app/assets ：launcher 的 assets 資料夾（含 indexes/ 與 objects/），用來建立原版術語庫
# /app/output ：輸出的資源包 zip
VOLUME ["/app/input", "/app/assets", "/app/output", "/app/index"]

CMD ["python", "-m", "lang_agent"]
