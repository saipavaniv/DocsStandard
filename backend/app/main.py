from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine
from app.routes.health import router as health_router
from app.routes.jobs import router as jobs_router
from app.routes.files import router as files_router

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="DocuStandard",
    version="1.0.0",
    description="Privacy-first document naming standardization system",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(jobs_router)
app.include_router(files_router)


@app.get("/")
def root():
    return {
        "status": "running",
        "application": "DocuStandard",
        "version": "1.0.0",
    }