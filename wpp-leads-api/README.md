# WPP Leads API

API para gerenciamento de leads, campanhas e disparos via WhatsApp Business Cloud API.

## Rodar localmente

python -m venv .venv

.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt

uvicorn app.main:app --reload

Acesse:

http://localhost:8000/health

http://localhost:8000/docs
