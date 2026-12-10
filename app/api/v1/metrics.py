from fastapi import APIRouter
from app.core.latency import latency_tracker

router = APIRouter(tags=["Metrics & Diagnostics"])

@router.get("/metrics/latency")
async def get_latency_metrics():
    return latency_tracker.get_metrics()
