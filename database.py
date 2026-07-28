import sqlite3
import json
from typing import List, Tuple

DB_NAME = "cars.db"

async def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER UNIQUE,
            username TEXT,
            first_name TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cars (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            brand TEXT,
            model TEXT,
            year INTEGER,
            price INTEGER,
            description TEXT,
            photos TEXT,
            sold INTEGER DEFAULT 0
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS favorites (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            car_id INTEGER
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            car_id INTEGER,
            name TEXT,
            phone TEXT,
            status TEXT DEFAULT 'В обработке'
        )
    """)

    conn.commit()
    conn.close()

async def get_user_by_telegram_id(telegram_id: int):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE telegram_id = ?", (telegram_id,))
    user = cursor.fetchone()
    conn.close()
    return user


async def create_user(telegram_id: int, username: str, first_name: str):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT OR IGNORE INTO users (telegram_id, username, first_name) VALUES (?, ?, ?)",
        (telegram_id, username, first_name)
    )
    conn.commit()
    conn.close()

async def add_car(brand: str, model: str, year: int, price: int, description: str, photos: List[str]):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    photos_json = json.dumps(photos)
    cursor.execute(
        "INSERT INTO cars (brand, model, year, price, description, photos) VALUES (?, ?, ?, ?, ?, ?)",
        (brand, model, year, price, description, photos_json)
    )
    conn.commit()
    conn.close()


async def get_all_cars(include_sold: bool = False):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    if include_sold:
        cursor.execute("SELECT id, brand, model, year, price, description, photos, sold FROM cars")
    else:
        cursor.execute("SELECT id, brand, model, year, price, description, photos, sold FROM cars WHERE sold = 0")

    rows = cursor.fetchall()
    conn.close()

    cars = []
    for row in rows:
        car = list(row)
        car[6] = json.loads(car[6]) if car[6] else []
        cars.append(car)
    return cars


async def delete_car(car_id: int):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM cars WHERE id = ?", (car_id,))
    conn.commit()
    conn.close()


async def mark_car_sold(car_id: int):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("UPDATE cars SET sold = 1 WHERE id = ?", (car_id,))
    conn.commit()
    conn.close()


async def add_to_favorites(user_id: int, car_id: int) -> tuple[bool, str]:
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("SELECT sold FROM cars WHERE id = ?", (car_id,))
    car = cursor.fetchone()

    if not car:
        conn.close()
        return False, "❌ Автомобиль не найден"

    if car[0] == 1:
        conn.close()
        return False, "❌ Автомобиль продан, нельзя добавить в избранное"

    cursor.execute(
        "SELECT 1 FROM favorites WHERE user_id = ? AND car_id = ?",
        (user_id, car_id)
    )

    if cursor.fetchone():
        conn.close()
        return False, "✅ Уже в избранном"

    cursor.execute(
        "INSERT INTO favorites (user_id, car_id) VALUES (?, ?)",
        (user_id, car_id)
    )
    conn.commit()
    conn.close()
    return True, "⭐ Добавлено в избранное"

async def get_favorites(user_id: int, include_sold: bool = False):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    if include_sold:
        cursor.execute(
            """
            SELECT c.id, c.brand, c.model, c.year, c.price, c.description, c.photos, c.sold
            FROM cars c
            JOIN favorites f ON c.id = f.car_id
            WHERE f.user_id = ?
            """,
            (user_id,)
        )
    else:
        cursor.execute(
            """
            SELECT c.id, c.brand, c.model, c.year, c.price, c.description, c.photos, c.sold
            FROM cars c
            JOIN favorites f ON c.id = f.car_id
            WHERE f.user_id = ? AND c.sold = 0 
            """,
            (user_id,)
        )

    rows = cursor.fetchall()
    conn.close()

    cars = []
    for row in rows:
        car = list(row)
        car[6] = json.loads(car[6]) if car[6] else []
        cars.append(car)
    return cars

async def is_favorite(user_id: int, car_id: int) -> bool:
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT 1 FROM favorites WHERE user_id = ? AND car_id = ?",
        (user_id, car_id)
    )
    exists = cursor.fetchone() is not None
    conn.close()
    return exists


async def add_application(user_id: int, car_id: int, name: str, phone: str):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO applications (user_id, car_id, name, phone) VALUES (?, ?, ?, ?)",
        (user_id, car_id, name, phone)
    )
    conn.commit()
    conn.close()


async def get_user_applications(user_id: int):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT a.car_id, c.brand, c.model, a.status
        FROM applications a
        JOIN cars c ON a.car_id = c.id
        WHERE a.user_id = ?
    """, (user_id,))
    apps = cursor.fetchall()
    conn.close()
    return apps


async def get_all_applications():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT a.user_id, a.car_id, c.brand, c.model, a.name, a.phone, a.status
        FROM applications a
        JOIN cars c ON a.car_id = c.id
    """)
    apps = cursor.fetchall()
    conn.close()
    return apps


async def get_cars_by_price(min_price: int, max_price: int, include_sold: bool = False):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    if include_sold:
        cursor.execute(
            """SELECT id, brand, model, year, price, description, photos, sold 
               FROM cars 
               WHERE price BETWEEN ? AND ?
               ORDER BY price""",
            (min_price, max_price)
        )
    else:
        cursor.execute(
            """SELECT id, brand, model, year, price, description, photos, sold 
               FROM cars 
               WHERE price BETWEEN ? AND ? AND sold = 0
               ORDER BY price""",
            (min_price, max_price)
        )

    rows = cursor.fetchall()
    conn.close()

    cars = []
    for row in rows:
        car = list(row)
        car[6] = json.loads(car[6]) if car[6] else []
        cars.append(car)
    return cars


async def get_car_by_id(car_id: int):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, brand, model, year, price, description, photos, sold FROM cars WHERE id = ?",
        (car_id,)
    )
    row = cursor.fetchone()
    conn.close()

    if row:
        car = list(row)
        car[6] = json.loads(car[6]) if car[6] else []
        return car
    return None
