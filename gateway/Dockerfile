# Construído a partir da raiz do projeto (para poder copiar a pasta comum/)
FROM python:3.12-slim

# Não roda como root dentro do contêiner
RUN useradd --create-home --uid 10001 helpdesk

WORKDIR /servico
COPY gateway/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# O gateway só usa os cabeçalhos de segurança da biblioteca comum
COPY comum/__init__.py comum/config.py comum/seguranca_http.py ./comum/
COPY gateway/app ./app

USER helpdesk
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/saude', timeout=3)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
