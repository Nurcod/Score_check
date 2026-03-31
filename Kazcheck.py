from fastapi import FastAPI
from pydantic import BaseModel
from typing import Optional
from datetime import datetime, timezone
app = FastAPI()


# Модели

class ScoreRequest(BaseModel):
    phone_number: str
    report_count: int
    last_reported: Optional[str] = None


class ScoreResponse(BaseModel):
    risk_score: int
    risk_level: str
    confidence: float
    fraud_indicators: list[str]

class HealthResponse(BaseModel):
    status: str
    service: str

#Логика скоринга

def get_pattern_score(phone_number: str) -> tuple[int, list[str]]:
    indicators = []

    if phone_number.startswith(("+7700", "+7707", "+7771")):
        indicators.append("Подозрительный префикс (часто используется для спама)")
        return 20, indicators

    if phone_number.startswith("+77172"):
        indicators.append("Городской номер (Астана)")
        return 0, indicators

    return 0, indicators


def get_report_score(report_count: int) -> tuple[int, list[str]]:
    indicators = []

    if report_count == 0:
        return 0, indicators

    indicators.append(f"Номер имеет {report_count} жалоб")

    if report_count <= 2:
        return 15, indicators
    elif report_count <= 10:
        return 25, indicators
    elif report_count <= 50:
        return 35, indicators
    else:
        return 40, indicators


def get_recency_score(last_reported: Optional[str]) -> tuple[int, list[str]]:
    indicators = []

    if last_reported is None:
        return 0, indicators

    try:
        last_dt = datetime.fromisoformat(last_reported.replace("Z", "+00:00"))
        now = datetime.now(timezone.utc)
        delta_days = (now - last_dt).days

        if delta_days <= 1:
            indicators.append("Последняя активность зафиксирована менее суток назад")
            return 40, indicators
        elif delta_days <= 7:
            indicators.append("Последняя активность зафиксирована менее недели назад")
            return 30, indicators
        elif delta_days <= 30:
            indicators.append("Последняя активность зафиксирована менее месяца назад")
            return 20, indicators
        else:
            indicators.append("Последняя активность зафиксирована более месяца назад")
            return 10, indicators

    except ValueError:
        return 0, indicators


def get_risk_level(score: int) -> str:
    if score <= 34:
        return "safe"
    elif score <= 67:
        return "suspicious"
    else:
        return "danger"


def get_confidence(phone_number: str, report_count: int, last_reported: Optional[str]) -> float:
    data_points = 0

    if phone_number.startswith(("+7700", "+7707", "+7771", "+77172")):
        data_points += 1

    if report_count > 0:
        data_points += 1

    if last_reported is not None:
        data_points += 1

    return round(min(1.0, (data_points / 3) + 0.1), 2)


def calculate_score(phone_number: str, report_count: int, last_reported: Optional[str]) -> ScoreResponse:
    pattern_score, pattern_indicators = get_pattern_score(phone_number)
    report_score, report_indicators = get_report_score(report_count)
    recency_score, recency_indicators = get_recency_score(last_reported)

    total_score = min(100, pattern_score + report_score + recency_score)
    risk_level = get_risk_level(total_score)
    confidence = get_confidence(phone_number, report_count, last_reported)
    fraud_indicators = pattern_indicators + report_indicators + recency_indicators

    return ScoreResponse(
        risk_score=total_score,
        risk_level=risk_level,
        confidence=confidence,
        fraud_indicators=fraud_indicators,
    )


#Эндпоинт

@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    return HealthResponse(status="ok", service="kazcheck-scoring")




@app.post("/score", response_model=ScoreResponse)
async def score_phone(request: ScoreRequest) -> ScoreResponse:
    return calculate_score(
        phone_number=request.phone_number,
        report_count=request.report_count,
        last_reported=request.last_reported,
    )