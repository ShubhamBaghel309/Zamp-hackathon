FROM node:22-bookworm-slim AS frontend
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY index.html vite.config.js ./
COPY frontend ./frontend
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
RUN useradd -m -u 1000 app && chown app:app /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY onboarding ./onboarding
COPY --from=frontend /app/dist ./dist
ENV PYTHONUNBUFFERED=1 COOKIE_SECURE=1
USER app
EXPOSE 7860
CMD ["uvicorn", "onboarding.app:app", "--host", "0.0.0.0", "--port", "7860"]
