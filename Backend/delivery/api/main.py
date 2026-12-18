
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="DecisionIQ API",
    description="Inventory intelligence, demand forecasting, risk detection, and optimization.",
    version="0.1.0",
)

# Frontend connection
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {
        "message": "Welcome to DecisionIQ",
        "status": "running",
        "version": "0.1.0",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "decisioniq-api",
    }


@app.get("/api")
def api_info():
    return {
        "application": "DecisionIQ",
        "version": "0.1.0",
        "modules": [
            "dashboard",
            "inventory",
            "risks",
            "agents",
            "forecasting",
            "delivery",
        ],
    }
