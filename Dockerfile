# Single-container image: builds the React frontend, then serves it and the
# FastAPI backend from one process. Used for Hugging Face Spaces (port 7860).

# ---- Stage 1: build frontend ----
FROM node:22-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---- Stage 2: runtime ----
FROM python:3.13-slim
# Hugging Face Spaces runs containers as UID 1000.
RUN useradd -m -u 1000 app
WORKDIR /home/app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# AI-content detector model: GPT-2 ONNX export (MIT licence), pinned to a commit
# so results match the calibration in backend/app/services/ai_detection/calibration.json.
ARG GPT2_REPO=Xenova/gpt2
ARG GPT2_REVISION=bf2c7f02e0b826c60d03af341171bde20893da66
RUN python -c "import os, urllib.request; \
base='https://huggingface.co/${GPT2_REPO}/resolve/${GPT2_REVISION}/'; \
dest='/home/app/models/gpt2'; os.makedirs(dest + '/onnx', exist_ok=True); \
[urllib.request.urlretrieve(base + f, f'{dest}/{f}') for f in ('tokenizer.json', 'onnx/model.onnx')]"

# Local grammar model: GECToR, bert-base-cased, ONNX (Apache-2.0, see its NOTICE), pinned to a commit
# so suggestions match the evaluation in docs/GRAMMAR_MODEL_EVALUATION.md.
ARG GEC_REPO=proofbird/gector-bert-en
ARG GEC_REVISION=1b999f25dd798388efa517dd0ab7c8746b90b75c
RUN python -c "import os, urllib.request; \
base='https://huggingface.co/${GEC_REPO}/resolve/${GEC_REVISION}/'; \
dest='/home/app/models/gector'; os.makedirs(dest, exist_ok=True); \
[urllib.request.urlretrieve(base + f, f'{dest}/{f}') for f in ('config.json', 'tokenizer.json', 'model.onnx', \
'verb-form-vocab.txt', 'LICENSE', 'NOTICE')]"
COPY backend/app ./app
COPY --from=frontend /build/dist /home/app/frontend-dist

# Free Spaces storage is not persistent: data in /tmp is lost on restart.
ENV LEXIS_ENVIRONMENT=production \
    LEXIS_FRONTEND_DIST=/home/app/frontend-dist \
    LEXIS_AI_DETECTOR_MODEL_DIR=/home/app/models/gpt2 \
    LEXIS_GEC_MODEL_DIR=/home/app/models/gector \
    LEXIS_DATABASE_URL=sqlite:////tmp/lexis.db \
    LEXIS_UPLOAD_DIR=/tmp/lexis-uploads \
    LEXIS_CORS_ORIGINS='[]'
USER app
EXPOSE 7860
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]
