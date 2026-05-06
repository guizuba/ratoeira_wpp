from fastapi import FastAPI

from app.api.campaigns import router as campaigns_router
from app.api.leads import router as leads_router
from app.api.webhook import router as webhook_router
from app.database.sqlite import init_db


app = FastAPI(
    title="WPP Leads API",
    description="API para campanhas e disparos via WhatsApp Business Cloud API.",
    version="0.1.0",
)


@app.on_event("startup")
def startup_event():
    init_db()


app.include_router(webhook_router, prefix="/webhook", tags=["Webhook"])
app.include_router(leads_router, prefix="/leads", tags=["Leads"])
app.include_router(campaigns_router, prefix="/campaigns", tags=["Campaigns"])


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "wpp-leads-api",
    }
