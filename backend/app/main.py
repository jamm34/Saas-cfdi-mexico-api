from fastapi import FastAPI
from app.api.v1.auth import router as auth_router
from app.api.v1.countries import router as countries_router
from app.api.v1.companies import router as companies_router
from app.api.v1.tax_profiles import router as tax_profiles_router
from app.api.v1.invoices import router as invoices_router

app = FastAPI(
    title="SaaS de Facturación Electrónica",
    description="API REST para facturación electrónica CFDI 4.0 de México",
    version="1.0.0"
)

app.include_router(countries_router)
app.include_router(auth_router)
app.include_router(companies_router)
app.include_router(tax_profiles_router)
app.include_router(invoices_router)
@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "message": "API de facturación electrónica funcionando"
    }