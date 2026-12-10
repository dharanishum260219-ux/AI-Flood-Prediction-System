from fastapi import APIRouter, Query
from ..schemas.api import Error, Prediction
from ..services.history_service import get_api_predictions

router = APIRouter()

@router.get("/predictions", response_model=list[Prediction], response_model_exclude_none=True, responses={503: {"model": Error}})
def list_predictions(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    return get_api_predictions(limit, offset)
