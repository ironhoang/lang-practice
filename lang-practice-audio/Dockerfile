FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Install torch CPU-only trước (nhỏ hơn nhiều so với CUDA build)
COPY requirements-torch.txt .
RUN pip install --no-cache-dir -r requirements-torch.txt

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Pre-download tất cả ML models vào image → không cần internet lúc runtime
ENV HF_HOME=/opt/hf_cache
RUN python -c "\
from faster_whisper import WhisperModel; \
WhisperModel('base', device='cpu', compute_type='int8'); \
print('faster-whisper base OK')"

RUN python -c "\
from silero_vad import load_silero_vad; \
load_silero_vad(); \
print('silero-vad OK')"

RUN python -c "\
from transformers import Wav2Vec2Model, Wav2Vec2Processor; \
Wav2Vec2Processor.from_pretrained('facebook/wav2vec2-base'); \
Wav2Vec2Model.from_pretrained('facebook/wav2vec2-base'); \
print('wav2vec2-base OK')"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8005"]
