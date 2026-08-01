from __future__ import annotations

from pathlib import Path
import os

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import delete, select

from .config import APP_NAME, DATA_DIR, FRONTEND_DIR
from .database import Base, engine, session_scope
from .models import CampaignPerformance, DataIssue, ExecutionLog, Inventory, ModelRun, Recommendation, ShopifyDaily
from .schemas import AIBriefRequest, OptimizerRequest, ReviewRequest
from .services.dashboard import summary as dashboard_summary
from .services.data_generator import generate_sample_data
from .services.explanations import generate_ai_brief
from .services.forecasting import forecast, response_curves, train_model
from .services.ingestion import get_issue_summary, ingest
from .services.optimizer import execute_approved, list_recommendations, review_recommendation, run_optimizer


app = FastAPI(title=APP_NAME, version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base.metadata.create_all(engine)

STATIC_DIR = FRONTEND_DIR / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def root() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/api/health")
def health() -> dict:
    with session_scope() as session:
        count = session.query(CampaignPerformance).count()
    return {"status": "ok", "app": APP_NAME, "records": count}


@app.post("/api/demo/reset")
def reset_demo() -> dict:
    generate_sample_data(DATA_DIR)
    with session_scope() as session:
        for model in [ExecutionLog, Recommendation, ModelRun, DataIssue, CampaignPerformance, Inventory, ShopifyDaily]:
            session.execute(delete(model))
    return {"status": "reset", "message": "Demo database cleared. Sample CSVs regenerated."}


@app.post("/api/ingestion/load-samples")
def load_samples() -> dict:
    paths = generate_sample_data(DATA_DIR)
    with session_scope() as session:
        result = ingest(session, paths["meta"], paths["google"], paths["sku_mapping"], paths["inventory"], paths["shopify_daily"])
        return {"status": "loaded", **result.as_dict()}


@app.post("/api/ingestion/upload")
async def upload_data(
    meta_file: UploadFile = File(...),
    google_file: UploadFile = File(...),
    sku_mapping_file: UploadFile = File(...),
    inventory_file: UploadFile = File(...),
    shopify_file: UploadFile | None = File(None),
) -> dict:
    try:
        meta_bytes = await meta_file.read()
        google_bytes = await google_file.read()
        mapping_bytes = await sku_mapping_file.read()
        inventory_bytes = await inventory_file.read()
        shopify_bytes = await shopify_file.read() if shopify_file else None
        with session_scope() as session:
            result = ingest(session, meta_bytes, google_bytes, mapping_bytes, inventory_bytes, shopify_bytes)
            return {"status": "loaded", **result.as_dict()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/ingestion/issues")
def issues() -> dict:
    with session_scope() as session:
        return get_issue_summary(session)


@app.get("/api/dashboard/summary")
def summary() -> dict:
    with session_scope() as session:
        return dashboard_summary(session)


@app.post("/api/forecast/train")
def train() -> dict:
    try:
        with session_scope() as session:
            return train_model(session)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/forecast/results")
def forecast_results(days: int = 7) -> dict:
    try:
        with session_scope() as session:
            return forecast(session, days=max(1, min(days, 30)))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/forecast/curves")
def curves() -> dict:
    try:
        with session_scope() as session:
            return {"curves": response_curves(session)}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/optimizer/run")
def optimize(request: OptimizerRequest) -> dict:
    try:
        with session_scope() as session:
            return run_optimizer(session, request)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/recommendations")
def recommendations() -> dict:
    with session_scope() as session:
        return {"recommendations": list_recommendations(session)}


@app.post("/api/recommendations/{recommendation_id}/approve")
def approve(recommendation_id: int, request: ReviewRequest) -> dict:
    try:
        with session_scope() as session:
            return review_recommendation(session, recommendation_id, "APPROVED", request.comment, request.adjusted_budget)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/recommendations/{recommendation_id}/reject")
def reject(recommendation_id: int, request: ReviewRequest) -> dict:
    try:
        with session_scope() as session:
            return review_recommendation(session, recommendation_id, "REJECTED", request.comment)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/recommendations/execute")
def execute() -> dict:
    with session_scope() as session:
        return execute_approved(session)


@app.post("/api/ai/brief")
def ai_brief(request: AIBriefRequest) -> dict:
    try:
        with session_scope() as session:
            return generate_ai_brief(session, request.recommendation_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")), reload=False)
