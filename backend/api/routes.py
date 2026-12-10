from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import JSONResponse
from ..database.connection import get_connection
from ..schemas.api import Health

router = APIRouter()

@router.get("/health", response_model=Health, responses={503: {"model": Health}})
def health(request: Request):
    try:
        with get_connection() as db:
            db.execute("SELECT 1")
        database_ready = True
    except Exception:
        database_ready = False
    model_ready = request.app.state.flood_model is not None and request.app.state.risk_model is not None
    ready = database_ready and model_ready
    result = {"status": "ok" if ready else "degraded", "modelReady": model_ready, "databaseReady": database_ready}
    if not database_ready:
        return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=result)
    if not model_ready:
        return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=result)
    return result

