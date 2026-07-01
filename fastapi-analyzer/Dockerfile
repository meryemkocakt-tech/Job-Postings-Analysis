FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
RUN pip install pytest httpx
RUN python -m spacy download en_core_web_sm
COPY *.py .
COPY tests/ tests/
CMD ["uvicorn", "job_analyzer:app", "--host", "0.0.0.0", "--port", "8000"]