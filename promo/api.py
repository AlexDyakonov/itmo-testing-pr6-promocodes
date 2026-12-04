from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from promo.domain import PromoError, Reason
from promo.pricing import PricingError, PricingFailure
from promo.service import PromoService

STATUS = {
    Reason.NOT_FOUND: 404,
    Reason.NOT_ACTIVE: 422,
    Reason.BELOW_MIN_AMOUNT: 422,
    Reason.LIMIT_EXHAUSTED: 409,
    Reason.ALREADY_USED_BY_USER: 409,
    Reason.INCOMPATIBLE: 409,
    PricingFailure.ORDER_NOT_FOUND: 404,
    PricingFailure.UNAVAILABLE: 503,
    PricingFailure.CONTRACT_VIOLATION: 502,
}


class ApplyRequest(BaseModel):
    code: str = Field(min_length=1)
    userId: str = Field(min_length=1)
    orderId: str = Field(min_length=1)


def create_app(service: PromoService) -> FastAPI:
    # Встроенная OpenTelemetry-телеметрия FastAPI сервису не нужна.
    app = FastAPI(title="Promo service", telemetry={"tracing": False, "metrics": False, "logs": False})

    @app.exception_handler(PromoError)
    def promo_error(_, e: PromoError):
        return JSONResponse(status_code=STATUS[e.reason], content={"error": e.reason.value, "message": e.message})

    @app.exception_handler(PricingError)
    def pricing_error(_, e: PricingError):
        return JSONResponse(status_code=STATUS[e.failure], content={"error": e.failure.value, "message": e.message})

    @app.post("/api/v1/promocodes/apply")
    def apply(req: ApplyRequest):
        q = service.apply(req.code, req.userId, req.orderId)
        return {"orderId": req.orderId, "code": service.repo.get(req.code).code,
                "originalAmount": str(q.original_amount), "discount": str(q.discount),
                "finalAmount": str(q.final_amount)}

    @app.get("/api/v1/promocodes/{code}/usage")
    def usage(code: str):
        promo = service.repo.get(code)
        if promo is None:
            raise HTTPException(404, "Промокод не найден")
        return {"code": promo.code, "usedCount": service.repo.usage(code).count}

    return app
