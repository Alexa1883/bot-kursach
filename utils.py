from pydantic import BaseModel, Field


def format_price(price: int) -> str:
    if price <= 0:
        return "Цена не указана"
    return f"{price:,} ₽".replace(",", " ")


def format_car_text(car: dict) -> str:
    return (
        f"🚗 {car['brand']} {car['model']}\n"
        f"📅 Год: {car['year']}\n"
        f"💰 Цена: {format_price(car['price'])}\n"
        f"{car['description']}"
    )


def get_simple_recommendation(cars: list) -> str:
    if not cars:
        return "Добавьте автомобили в каталог."

    cheap = min(cars, key=lambda x: x["price"])
    return f"Рекомендуем обратить внимание на {cheap['brand']} {cheap['model']} — самое доступное авто."


class CarInput(BaseModel):
    brand: str = Field(min_length=2)
    model: str = Field(min_length=1)
    year: int = Field(ge=1950, le=2025)
    price: int = Field(gt=0)
