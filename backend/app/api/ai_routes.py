from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.assistant import answer_emergency_query
from app.ai.crowd_predictor import analyze_crowd_density
from app.ai.risk_predictor import risk_predictor
from app.ai.route_recommender import recommend_optimal_route
from app.database.session import get_db
from app.models.domain import Person
from app.schemas.schemas import AssistantQueryRequest, RiskPredictRequest, RouteRecommendRequest
from app.services.evacuation_service import build_building_graph

router = APIRouter(prefix="/api/ai", tags=["AI & Machine Learning"])


@router.post("/predict-risk")
def predict_hazard_risk(payload: RiskPredictRequest):
    return risk_predictor.predict(
        hazard_type=payload.hazard_type,
        intensity=payload.intensity,
        distance_from_source=payload.distance_from_source,
        time_since_detection_min=payload.time_since_detection_min,
        ventilation_index=payload.ventilation_index,
        temperature_delta_c=payload.temperature_delta_c,
        local_crowd_density=payload.local_crowd_density,
        model_choice=payload.model_choice,
    )


@router.get("/model-metrics")
def get_model_metrics():
    return risk_predictor.get_evaluation_metrics()


@router.get("/crowd-density/{building_id}")
def get_crowd_density(building_id: int, db: Session = Depends(get_db)):
    return analyze_crowd_density(db, building_id)


@router.post("/recommend-route")
def recommend_route(payload: RouteRecommendRequest, db: Session = Depends(get_db)):
    person = db.query(Person).filter(Person.id == payload.person_id, Person.building_id == payload.building_id).first()
    if not person:
        raise HTTPException(status_code=404, detail="Person not found in building")
    graph, floors_by_id, exits_by_id = build_building_graph(db, payload.building_id)
    return recommend_optimal_route(
        graph=graph,
        person=person,
        floors_by_id=floors_by_id,
        exits_by_id=exits_by_id,
        constraints={
            "max_risk_score": payload.max_risk_score,
            "require_accessible": payload.require_accessible,
        },
    )


@router.post("/assistant")
async def emergency_assistant(payload: AssistantQueryRequest, db: Session = Depends(get_db)):
    return await answer_emergency_query(db, payload.building_id, payload.question)
