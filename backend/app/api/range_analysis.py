from fastapi import APIRouter,HTTPException
from pydantic import Field
from app.api.routes import DB
from app.schemas.spatial import StrictModel
from app.services import range_analysis
router=APIRouter(prefix='/api/tools',tags=['范围统计'])
class RangeAnalysis(StrictModel):
    range_layer_id:int
    target_layer_ids:list[int]=Field(default_factory=list,max_length=60)
    population_layer_id:int|None=None
@router.post('/range-analysis')
def analyse(body:RangeAnalysis,db:DB):
    try:return range_analysis.analyse(db,body.range_layer_id,body.target_layer_ids,body.population_layer_id)
    except (ValueError,OSError) as exc:raise HTTPException(422,str(exc)) from exc
