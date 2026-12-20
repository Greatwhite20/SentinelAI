from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import Base, engine
from app.models import metric  # noqa: F401  (registers the table)
from app.routes import metrics

Base.metadata.create_all(bind=engine)  # fine for now; migrations (Alembic) later

app = FastAPI(title="SentinelAI")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(metrics.router)


@app.get("/health")
def health():
    return {"status": "ok"}
