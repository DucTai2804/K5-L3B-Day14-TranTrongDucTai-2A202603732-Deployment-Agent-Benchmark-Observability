from fastapi import HTTPException, status
from app.config import settings
from app.redis_client import r

PRICE_INPUT_PER_1K = 0.00015
PRICE_OUTPUT_PER_1K = 0.0006

def check_budget() -> None:
    """Gọi TRƯỚC khi gọi LLM. Hết budget → raise HTTPException(status_code=402)."""
    max_budget = min(settings.daily_budget_usd, settings.monthly_budget_usd)
    redis_key = f"cost:total:{settings.agent_api_key or 'default'}"
    try:
        val = r.get(redis_key)
        current_cost = float(val) if val else 0.0
        if current_cost >= max_budget:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail="Budget exceeded. Payment required."
            )
    except HTTPException:
        raise
    except Exception:
        pass

def record_cost(input_tokens: int, output_tokens: int) -> float:
    """Gọi SAU khi gọi LLM. Cộng chi phí của request vào tổng, trả về chi phí request."""
    cost = (input_tokens * PRICE_INPUT_PER_1K + output_tokens * PRICE_OUTPUT_PER_1K) / 1000.0
    if cost <= 0:
        cost = 0.000005
    redis_key = f"cost:total:{settings.agent_api_key or 'default'}"
    try:
        r.incrbyfloat(redis_key, cost)
    except Exception:
        pass
    return cost
