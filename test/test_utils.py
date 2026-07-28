import pytest
from pydantic import ValidationError

from utils import (
    format_price,
    format_car_text,
    get_simple_recommendation,
    CarInput
)


def test_format_price():
    assert format_price(1500000) == "1 500 000 ₽"
    assert format_price(0) == "Цена не указана"


def test_format_car_text():
    car = {
        "brand": "Mazda",
        "model": "MX-5",
        "year": 1998,
        "price": 900000,
        "description": "Легендарный родстер"
    }

    text = format_car_text(car)
    assert "Mazda MX-5" in text
    assert "1998" in text
    assert "900 000 ₽" in text


def test_recommendation():
    cars = [
        {"brand": "BMW", "model": "X5", "price": 3000000},
        {"brand": "Mazda", "model": "MX-5", "price": 900000}
    ]

    rec = get_simple_recommendation(cars)
    assert "Mazda" in rec


def test_car_input_valid():
    car = CarInput(
        brand="Nissan",
        model="Silvia",
        year=1999,
        price=1200000
    )
    assert car.year == 1999


def test_car_input_invalid_year():
    with pytest.raises(ValidationError):
        CarInput(
            brand="Nissan",
            model="Skyline",
            year=1800,
            price=1000000
        )
