from fastapi import APIRouter

from app.deps import CurrentUser, DbDep
from app.schemas import ReorderSuggestion
from app.services.forecast import reorder_suggestions

router = APIRouter(prefix="/forecast", tags=["forecast"])


@router.get("/reorder-suggestions", response_model=list[ReorderSuggestion])
def suggestions(db: DbDep, _user: CurrentUser):
    return reorder_suggestions(db)
