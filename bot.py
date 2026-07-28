import asyncio
import sqlite3
import json
from aiogram import Bot, Dispatcher
from aiogram.types import (
    Message, ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton,
    CallbackQuery
)
from aiogram.filters import Command
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from aiogram.types import InputMediaPhoto

from config import BOT_TOKEN
from database import (
    init_db,
    get_user_by_telegram_id,
    create_user,
    add_car,
    get_all_cars,
    delete_car,
    mark_car_sold,
    add_to_favorites,
    get_favorites,
    add_application,
    get_user_applications,
    get_all_applications,
    get_car_by_id,
    DB_NAME
)

ADMIN_ID = 1295612016

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

def highlight(text: str, query: str) -> str:
    if not query:
        return text
    return text.replace(query, f"<b><u>{query}</u></b>")

def main_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📋 Каталог")],
            [KeyboardButton(text="🔍 Поиск авто")],
            [KeyboardButton(text="💰 Фильтр по цене")],
            [KeyboardButton(text="⭐ Избранное")],
            [KeyboardButton(text="📝 Мои заявки")]
        ],
        resize_keyboard=True
    )

def admin_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📋 Каталог")],
            [KeyboardButton(text="🔍 Поиск авто")],
            [KeyboardButton(text="💰 Фильтр по цене")],
            [KeyboardButton(text="⭐ Избранное")],
            [KeyboardButton(text="➕ Добавить авто")],
            [KeyboardButton(text="🗑 Удалить авто")],
            [KeyboardButton(text="📊 Заявки")],
            [KeyboardButton(text="🔐 Админ-панель")]
        ],
        resize_keyboard=True
    )

def admin_panel():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="➕ Добавить авто")],
            [KeyboardButton(text="🗑 Удалить авто")],
            [KeyboardButton(text="📊 Заявки")],
            [KeyboardButton(text="⬅️ Назад")]
        ],
        resize_keyboard=True
    )

def car_kb(car_id: int, user_id: int):
    buttons = [
        [InlineKeyboardButton(text="⭐ В избранное", callback_data=f"fav_{car_id}")]
    ]

    if user_id == ADMIN_ID:
        buttons.append([InlineKeyboardButton(text="✅ Продано", callback_data=f"sold_{car_id}")])
    else:
        buttons.append([InlineKeyboardButton(text="📝 Оставить заявку", callback_data=f"app_{car_id}")])

    return InlineKeyboardMarkup(inline_keyboard=buttons)

def pagination_kb(car_index: int, photo_index: int, car_id: int, total_photos: int, user_id: int, total_cars: int, is_sold: bool = False):
    buttons = [
        [
            InlineKeyboardButton(text="⬅️ Фото", callback_data=f"photo_prev_{car_index}_{photo_index}"),
            InlineKeyboardButton(text="➡️ Фото", callback_data=f"photo_next_{car_index}_{photo_index}")
        ],
        [
            InlineKeyboardButton(text="⬅️ Авто", callback_data=f"car_prev_{car_index}"),
            InlineKeyboardButton(text="➡️ Авто", callback_data=f"car_next_{car_index}")
        ],
        [
            InlineKeyboardButton(text="🔽 Дешевле", callback_data="sort_price_asc"),
            InlineKeyboardButton(text="🔼 Дороже", callback_data="sort_price_desc")
        ],
        [
            InlineKeyboardButton(text="🔎 Поиск", callback_data="search_inside")
        ],
        [
            InlineKeyboardButton(text="🔄 Сброс поиска", callback_data="reset_search")
        ],
        [
            InlineKeyboardButton(text="⭐ В избранное", callback_data=f"fav_{car_id}")
        ]
    ]

    if user_id == ADMIN_ID:
        if is_sold:
            buttons.append([InlineKeyboardButton(text="🔄 Вернуть в продажу", callback_data=f"unsold_{car_id}")])
        else:
            buttons.append([InlineKeyboardButton(text="✅ Продано", callback_data=f"sold_{car_id}")])
    else:
        if not is_sold:
            buttons.append([InlineKeyboardButton(text="📝 Оставить заявку", callback_data=f"app_{car_id}")])
        else:
            buttons.append([InlineKeyboardButton(text="❌ ПРОДАНО", callback_data="ignore")])

    buttons.append([
        InlineKeyboardButton(
            text=f"🚗 {car_index + 1} / {total_cars}",
            callback_data="ignore"
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)

class AddCarState(StatesGroup):
    brand = State()
    model = State()
    year = State()
    confirm_year = State()
    price = State()
    description = State()
    photos = State()

class AdminStates(StatesGroup):
    waiting_for_car_id_to_delete = State()

class SearchState(StatesGroup):
    query = State()

class ApplicationState(StatesGroup):
    name = State()
    phone = State()

class PriceFilterState(StatesGroup):
    min_price = State()
    max_price = State()

@dp.message(Command("start"))
async def start_handler(message: Message):
    user = await get_user_by_telegram_id(message.from_user.id)
    if not user:
        await create_user(
            message.from_user.id,
            message.from_user.username,
            message.from_user.first_name
        )

    menu = admin_menu() if message.from_user.id == ADMIN_ID else main_menu()
    await message.answer(
        "🚗 Добро пожаловать в автокаталог!",
        reply_markup=menu
    )

user_catalog = {}

@dp.message(lambda m: m.text == "📋 Каталог")
async def show_catalog(message: Message):
    cars = await get_all_cars()
    if not cars:
        await message.answer("🚫 Авто нет")
        return

    brands = sorted(set(car[1] for car in cars))

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=brand, callback_data=f"brand_{brand}")]
            for brand in brands
        ]
    )

    await message.answer("🏷 Выберите марку:", reply_markup=keyboard)

@dp.callback_query(lambda c: c.data.startswith("brand_"))
async def select_brand(callback: CallbackQuery):
    brand = callback.data.replace("brand_", "")

    cars = await get_all_cars()
    filtered = [car for car in cars if car[1] == brand]

    if not filtered:
        await callback.answer("Нет авто этой марки")
        return

    user_catalog[callback.from_user.id] = filtered
    user_catalog.setdefault("full_catalog", {})[callback.from_user.id] = await get_all_cars()

    await callback.message.delete()
    await send_car(callback, callback.from_user.id, 0, 0)
    await callback.answer()

async def send_car(chat_or_callback, user_id: int, car_index: int, photo_index: int = 0):
    cars = user_catalog.get(user_id, [])
    total_cars = len(cars)

    if total_cars == 0:
        if isinstance(chat_or_callback, Message):
            await chat_or_callback.answer("🚫 В каталоге нет автомобилей")
        else:
            await chat_or_callback.message.answer("🚫 В каталоге нет автомобилей")
        return

    car_index = car_index % total_cars if total_cars > 0 else 0
    car = cars[car_index]

    photos = car[6]
    total_photos = len(photos)

    if total_photos > 0:
        photo_index %= total_photos
    else:
        photo_index = 0

    status = "✅ ПРОДАНО" if car[7] == 1 else "🟢 В ПРОДАЖЕ"

    text = (
        f"🚗 <b>{car[1]} {car[2]}</b>\n"
        f"📅 Год: {car[3]}\n"
        f"💰 Цена: {car[4]:,} ₽\n"
        f"📊 Статус: {status}\n\n"
        f"{car[5]}\n\n"
        f"📸 Фото {photo_index + 1}/{total_photos if total_photos else 1}\n"
        f"🚗 Авто {car_index + 1}/{total_cars}"
    )

    keyboard = pagination_kb(
        car_index,
        photo_index,
        car[0],
        total_photos,
        user_id,
        total_cars,
        is_sold=(car[7] == 1)
    )

    try:
        if isinstance(chat_or_callback, Message):
            if photos:
                await chat_or_callback.answer_photo(
                    photo=photos[photo_index],
                    caption=text,
                    parse_mode="HTML",
                    reply_markup=keyboard
                )
            else:
                await chat_or_callback.answer(
                    text,
                    reply_markup=keyboard,
                    parse_mode="HTML"
                )
        else:
            if photos:
                await chat_or_callback.message.edit_media(
                    media=InputMediaPhoto(
                        media=photos[photo_index],
                        caption=text,
                        parse_mode="HTML"
                    ),
                    reply_markup=keyboard
                )
            else:
                await chat_or_callback.message.edit_caption(
                    caption=text,
                    reply_markup=keyboard,
                    parse_mode="HTML"
                )
    except Exception as e:
        if photos:
            await chat_or_callback.message.answer_photo(
                photo=photos[photo_index],
                caption=text,
                parse_mode="HTML",
                reply_markup=keyboard
            )
        else:
            await chat_or_callback.message.answer(
                text,
                reply_markup=keyboard,
                parse_mode="HTML"
            )

@dp.callback_query(lambda c: c.data == "ignore")
async def ignore_callback(callback: CallbackQuery):
    await callback.answer()

@dp.callback_query(lambda c: c.data == "search_inside")
async def search_inside_start(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id

    if user_id not in user_catalog or not user_catalog[user_id]:
        await callback.answer("❌ Список пуст", show_alert=True)
        return

    await state.update_data(search_type="inside")
    await callback.message.answer("🔎 Введите модель / ключевое слово:")
    await state.set_state(SearchState.query)
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("photo_"))
async def paginate_photos(callback: CallbackQuery):
    user_id = callback.from_user.id
    cars = user_catalog.get(user_id, [])

    if not cars:
        await callback.answer("🚫 Список авто пуст", show_alert=True)
        return

    _, direction, car_index, photo_index = callback.data.split("_")
    car_index = int(car_index)
    photo_index = int(photo_index)

    car = cars[car_index]
    total_photos = len(car[6])

    if total_photos == 0:
        await callback.answer("❌ У этой машины нет фото", show_alert=True)
        return

    if direction == "next":
        photo_index = (photo_index + 1) % total_photos
    else:
        photo_index = (photo_index - 1) % total_photos

    await send_car(callback, user_id, car_index, photo_index)
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("car_"))
async def paginate_cars(callback: CallbackQuery):
    user_id = callback.from_user.id
    cars = user_catalog.get(user_id, [])

    if not cars:
        await callback.answer("🚫 Список авто пуст", show_alert=True)
        return

    _, direction, car_index = callback.data.split("_")
    car_index = int(car_index)

    if direction == "next":
        car_index = (car_index + 1) % len(cars)
    else:
        car_index = (car_index - 1) % len(cars)

    await send_car(callback, user_id, car_index, 0)
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("sold_"))
async def sold_car(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    car_id = int(callback.data.split("_")[1])
    await mark_car_sold(car_id)

    user_id = callback.from_user.id
    cars = user_catalog.get(user_id, [])

    car_index = 0

    for i, car in enumerate(cars):
        if car[0] == car_id:
            car_index = i
            car[7] = 1
            break

    await send_car(callback, user_id, car_index, 0)
    await callback.answer("Авто отмечено как проданное")

@dp.callback_query(lambda c: c.data.startswith("unsold_"))
async def unsold_car(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    car_id = int(callback.data.split("_")[1])

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("UPDATE cars SET sold = 0 WHERE id = ?", (car_id,))
    conn.commit()
    conn.close()

    user_id = callback.from_user.id
    cars = user_catalog.get(user_id, [])

    car_index = 0

    for i, car in enumerate(cars):
        if car[0] == car_id:
            car_index = i
            car[7] = 0
            break

    await send_car(callback, user_id, car_index, 0)
    await callback.answer("Авто возвращено в продажу")

@dp.callback_query(lambda c: c.data.startswith("sort_price_"))
async def sort_by_price(callback: CallbackQuery):
    user_id = callback.from_user.id

    if user_id not in user_catalog:
        await callback.answer("Каталог пуст")
        return

    cars = user_catalog[user_id]

    if callback.data == "sort_price_asc":
        cars.sort(key=lambda x: x[4])
    else:
        cars.sort(key=lambda x: x[4], reverse=True)

    user_catalog[user_id] = cars

    await callback.message.delete()
    await send_car(callback.message.chat.id, user_id, 0, 0)
    await callback.answer("🔄 Отсортировано")

@dp.message(lambda m: m.text == "➕ Добавить авто" and m.from_user.id == ADMIN_ID)
async def add_car_start(message: Message, state: FSMContext):
    await message.answer("Марка авто:")
    await state.set_state(AddCarState.brand)

@dp.message(AddCarState.brand)
async def add_car_brand(message: Message, state: FSMContext):
    brand = message.text.strip()
    if not brand or len(brand) > 50:
        await message.answer("❌ Марка не может быть пустой или длиннее 50 символов. Введите марку:")
        return
    await state.update_data(brand=brand)
    await message.answer("Модель:")
    await state.set_state(AddCarState.model)

@dp.message(AddCarState.model)
async def add_car_model(message: Message, state: FSMContext):
    model = message.text.strip()
    if not model or len(model) > 50:
        await message.answer("❌ Модель не может быть пустой или длиннее 50 символов. Введите модель:")
        return
    await state.update_data(model=model)
    await message.answer("Год:")
    await state.set_state(AddCarState.year)

@dp.message(AddCarState.year)
async def add_car_year(message: Message, state: FSMContext):
    from datetime import datetime
    current_year = datetime.now().year

    if not message.text.isdigit():
        await message.answer("❌ Ошибка: Год выпуска должен быть числом. Введите корректный год:")
        return

    year = int(message.text)

    if year < 1886:
        await message.answer("❌ Ошибка: Год не может быть раньше 1886 (первый автомобиль). Введите корректный год:")
        return

    if year > current_year + 1:
        await message.answer(f"❌ Ошибка: Год не может быть больше {current_year + 1}. Введите корректный год:")
        return

    if year < 1900:
        await state.update_data(year=year)
        await message.answer(
            f"⚠️ Внимание: Вы ввели {year} год - это очень старый автомобиль. "
            "Если это правильно, введите 'да' для подтверждения, "
            "или введите другой год:"
        )
        await state.set_state(AddCarState.confirm_year)
        return

    await state.update_data(year=year)
    await message.answer("Цена:")
    await state.set_state(AddCarState.price)

@dp.message(AddCarState.confirm_year)
async def confirm_old_year(message: Message, state: FSMContext):
    if message.text.lower() in ['да', 'yes', 'подтверждаю', 'д', 'y']:
        await message.answer("Цена:")
        await state.set_state(AddCarState.price)
    else:
        await message.answer("Введите год заново:")
        await state.set_state(AddCarState.year)

@dp.message(AddCarState.price)
async def add_car_price(message: Message, state: FSMContext):
    text = message.text.replace(" ", "").replace(",", "").replace(".", "")

    if not text.isdigit():
        await message.answer(
            "❌ Ошибка: Цена должна быть положительным числом. Введите корректную цену:"
        )
        return

    price = int(text)

    if price <= 0:
        await message.answer(
            "❌ Ошибка: Цена должна быть больше 0. Введите корректную цену:"
        )
        return

    await state.update_data(price=price)
    await message.answer("Описание:")
    await state.set_state(AddCarState.description)

@dp.message(AddCarState.description)
async def add_car_description(message: Message, state: FSMContext):
    import html
    escaped_description = html.escape(message.text)
    await state.update_data(description=escaped_description, photos=[])
    await message.answer("Отправь фото. Когда закончишь — напиши /done")
    await state.set_state(AddCarState.photos)

@dp.message(AddCarState.photos)
async def add_car_photos(message: Message, state: FSMContext):
    data = await state.get_data()

    if message.text == "/done":
        if not data.get("photos"):
            await message.answer("❗ Нужно хотя бы одно фото")
            return

        price_str = str(data["price"]).replace(".", "").replace(",", "")
        price = int(price_str)

        await add_car(
            brand=data["brand"],
            model=data["model"],
            year=int(data["year"]),
            price=price,
            description=data["description"],
            photos=data["photos"]
        )

        await message.answer("✅ Авто добавлено")
        await state.clear()
        return

    if message.photo:
        photos = data.get("photos", [])
        photos.append(message.photo[-1].file_id)
        await state.update_data(photos=photos)
        await message.answer("📸 Фото добавлено, добавьте ещё фото или /done для завершения")
    else:
        await message.answer("❗ Отправьте фото или /done для завершения")

@dp.message(lambda m: m.text == "🗑 Удалить авто" and m.from_user.id == ADMIN_ID)
async def remove_car(message: Message, state: FSMContext):
    cars = await get_all_cars()
    if not cars:
        await message.answer("Нет авто")
        return

    text = "\n".join([f"{c[0]} — {c[1]} {c[2]}" for c in cars])
    await message.answer(f"Введи ID авто для удаления:\n{text}")
    await state.set_state(AdminStates.waiting_for_car_id_to_delete)

@dp.message(AdminStates.waiting_for_car_id_to_delete)
async def delete_by_id(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ Введите числовой ID")
        return

    car_id = int(message.text)
    car = await get_car_by_id(car_id)

    if not car:
        await message.answer("❌ Автомобиль с таким ID не найден")
        await state.clear()
        return

    await delete_car(car_id)
    await message.answer(f"🗑 Авто #{car_id} удалено")
    await state.clear()

@dp.callback_query(lambda c: c.data.startswith("fav_"))
async def add_favorite(callback: CallbackQuery):
    try:
        car_id = int(callback.data.split("_")[1])
    except (IndexError, ValueError):
        await callback.answer("❌ Некорректный ID автомобиля", show_alert=True)
        return

    success, message_text = await add_to_favorites(
        callback.from_user.id,
        car_id
    )

    if success:
        await callback.answer("⭐ Добавлено в избранное")
    else:
        await callback.answer(message_text, show_alert=True)

@dp.message(lambda m: m.text == "⭐ Избранное")
async def show_favorites(message: Message):
    cars = await get_favorites(message.from_user.id, include_sold=False)
    if not cars:
        await message.answer("⭐ Избранное пусто или все авто проданы")
        return

    for car in cars:
        status = "✅ ПРОДАНО" if car[7] == 1 else "🟢 В ПРОДАЖЕ"
        text = (
            f"⭐ <b>{car[1]} {car[2]}</b>\n"
            f"📅 Год: {car[3]}\n"
            f"💰 Цена: {car[4]:,} ₽\n"
            f"📊 Статус: {status}"
        )

        photo = car[6][0] if car[6] else None

        if photo:
            await message.answer_photo(
                photo=photo,
                caption=text,
                parse_mode="HTML"
            )
        else:
            await message.answer(
                text,
                parse_mode="HTML"
            )

@dp.message(lambda m: m.text == "🔍 Поиск авто")
async def start_search(message: Message, state: FSMContext):
    await state.update_data(search_type="global")
    await message.answer("🔍 Введите марку или модель авто:")
    await state.set_state(SearchState.query)

@dp.callback_query(lambda c: c.data.startswith("app_"))
async def start_application(callback: CallbackQuery, state: FSMContext):
    car_id = int(callback.data.split("_")[1])

    car = await get_car_by_id(car_id)
    if not car:
        await callback.answer("❌ Автомобиль не найден", show_alert=True)
        return

    if car[7] == 1:  # sold = 1
        await callback.answer("❌ Этот автомобиль уже продан", show_alert=True)
        return

    await state.update_data(car_id=car_id)
    await callback.message.answer("Введите ваше имя:")
    await state.set_state(ApplicationState.name)
    await callback.answer()

@dp.message(ApplicationState.name)
async def app_name(message: Message, state: FSMContext):
    name = message.text.strip()

    if not name:
        await message.answer("❌ Имя не может быть пустым. Введите ваше имя:")
        return

    if len(name) < 2:
        await message.answer("❌ Имя слишком короткое. Введите имя минимум из 2 символов:")
        return

    if len(name) > 100:
        await message.answer("❌ Имя слишком длинное. Максимум 100 символов. Введите имя:")
        return

    import re
    if any(char.isdigit() for char in name) and len(re.findall(r'\d', name)) > 3:
        await message.answer(
            "❌ Имя может содержать только буквы, пробелы, дефисы и апострофы. "
            "Введите корректное имя:"
        )
        return

    await state.update_data(name=name)
    await message.answer("Введите номер телефона:")
    await state.set_state(ApplicationState.phone)

@dp.message(lambda m: m.text == "📝 Мои заявки")
async def show_user_applications(message: Message):
    apps = await get_user_applications(message.from_user.id)
    if not apps:
        await message.answer("У вас нет заявок")
        return

    text = ""
    for app in apps:
        car_id, brand, model, status = app
        text += f"🚗 {brand} {model}\n📌 Статус: {status}\n\n"

    await message.answer(text)

@dp.message(lambda m: m.text == "📊 Заявки" and m.from_user.id == ADMIN_ID)
async def show_all_applications(message: Message):
    apps = await get_all_applications()
    if not apps:
        await message.answer("Заявок пока нет")
        return

    text = ""
    for app in apps:
        user_id, car_id, brand, model, name, phone, status = app
        text += (
            f"🆔 Пользователь: {user_id}\n"
            f"🚗 {brand} {model}\n"
            f"Имя: {name}\nТелефон: {phone}\n"
            f"Статус: {status}\n\n"
        )

    await message.answer(text)

@dp.message(lambda m: m.text == "💰 Фильтр по цене")
async def filter_price_start(message: Message, state: FSMContext):
    await message.answer("Введите минимальную цену:")
    await state.set_state(PriceFilterState.min_price)

@dp.message(PriceFilterState.min_price)
async def filter_min_price(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ Введите число")
        return

    min_price = int(message.text)

    if min_price < 0:
        await message.answer("❌ Минимальная цена не может быть отрицательной. Введите значение:")
        return

    if min_price > 10_000_000_000:
        await message.answer("❌ Слишком большая цена. Введите значение до 10 000 000 000:")
        return

    await state.update_data(min_price=min_price)
    await message.answer(f"Минимальная цена: {min_price:,} ₽\nВведите максимальную цену:")
    await state.set_state(PriceFilterState.max_price)

@dp.message(PriceFilterState.max_price)
async def filter_max_price(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ Введите число")
        return

    data = await state.get_data()
    min_price = data["min_price"]
    max_price = int(message.text)

    if max_price < min_price:
        await message.answer(
            "❌ Максимальная цена не может быть меньше минимальной. "
            f"Минимальная цена: {min_price:,} ₽\n"
            "Введите максимальную цену заново:"
        )
        return

    if max_price > 10_000_000_000:
        max_price = 10_000_000_000
        await message.answer(f"⚠️ Максимальная цена ограничена {max_price:,} ₽")

    from database import get_cars_by_price
    cars = await get_cars_by_price(min_price, max_price)

    if not cars:
        await message.answer(
            f"🚫 Нет автомобилей в диапазоне цен: "
            f"{min_price:,} - {max_price:,} ₽\n"
            "Попробуйте другие значения."
        )
        await state.clear()
        return

    user_id = message.from_user.id

    formatted_cars = []
    for car in cars:
        car_list = list(car)
        if isinstance(car_list[6], str):
            car_list[6] = json.loads(car_list[6]) if car_list[6] else []
        formatted_cars.append(car_list)

    user_catalog[user_id] = formatted_cars
    user_catalog.setdefault("full_catalog", {})[user_id] = formatted_cars.copy()

    await send_car(message.chat.id, user_id, 0, 0)
    await state.clear()

@dp.message(SearchState.query)
async def process_search(message: Message, state: FSMContext):
    user_id = message.from_user.id
    query = message.text.lower()

    data = await state.get_data()
    search_type = data.get("search_type", "global")

    if search_type == "inside":
        cars = user_catalog.get(user_id, [])
        if not cars:
            await message.answer("❌ Сначала откройте каталог")
            await state.clear()
            return

        if "full_catalog" not in user_catalog:
            user_catalog["full_catalog"] = {}
        if user_id not in user_catalog["full_catalog"]:
            user_catalog["full_catalog"][user_id] = cars.copy()

        filtered = [
            car for car in cars
            if query in car[1].lower()
               or query in car[2].lower()
               or query in car[5].lower()
        ]
    else:
        cars = await get_all_cars(include_sold=False)
        user_catalog["full_catalog"] = user_catalog.get("full_catalog", {})
        user_catalog["full_catalog"][user_id] = cars.copy()

        filtered = [
            car for car in cars
            if query in car[1].lower()
               or query in car[2].lower()
        ]

    user_catalog.setdefault("last_query", {})[user_id] = query

    if not filtered:
        await message.answer("❌ Ничего не найдено")
        await state.clear()
        return

    user_catalog[user_id] = filtered

    await send_car(message.chat.id, user_id, 0, 0)
    await state.clear()

@dp.message(ApplicationState.phone)
async def app_phone(message: Message, state: FSMContext):
    phone = message.text.strip()

    if not phone:
        await message.answer("❌ Номер телефона не может быть пустым. Введите номер телефона:")
        return

    import re
    cleaned_phone = re.sub(r'[\s\(\)\-]', '', phone)

    if cleaned_phone.startswith('+'):
        if not cleaned_phone[1:].isdigit():
            await message.answer("❌ Некорректный номер. После '+' должны быть только цифры. Введите корректный номер:")
            return
    else:
        if not cleaned_phone.isdigit():
            await message.answer("❌ Некорректный номер. Номер должен содержать только цифры. Введите корректный номер:")
            return

    digits_only = cleaned_phone[1:] if cleaned_phone.startswith('+') else cleaned_phone

    if digits_only.startswith(('7', '8')):
        if len(digits_only) == 11:
            pass
        elif len(digits_only) == 10:
            pass
        else:
            await message.answer(
                f"❌ Некорректная длина номера ({len(digits_only)} цифр). "
                "Российский номер должен содержать 10-11 цифр. Введите корректный номер:"
            )
            return
    else:
        if len(digits_only) < 5:
            await message.answer(
                "❌ Номер слишком короткий. Минимум 5 цифр. Введите корректный номер:"
            )
            return
        if len(digits_only) > 15:
            await message.answer(
                "❌ Номер слишком длинный. Максимум 15 цифр. Введите корректный номер:"
            )
            return

    if digits_only.startswith('8'):
        formatted_phone = '+7' + digits_only[1:]
    elif digits_only.startswith('7'):
        formatted_phone = '+' + digits_only
    else:
        formatted_phone = '+' + digits_only

    data = await state.get_data()
    await add_application(
        user_id=message.from_user.id,
        car_id=data["car_id"],
        name=data["name"],
        phone=formatted_phone
    )

    await message.answer("✅ Ваша заявка отправлена")
    await state.clear()

@dp.callback_query(lambda c: c.data == "reset_search")
async def reset_search(callback: CallbackQuery):
    user_id = callback.from_user.id

    if "full_catalog" not in user_catalog:
        await callback.answer("❌ Нечего сбрасывать", show_alert=True)
        return

    user_catalog[user_id] = user_catalog["full_catalog"][user_id]
    user_catalog.get("last_query", {}).pop(user_id, None)

    await callback.message.delete()
    await send_car(callback.message.chat.id, user_id, 0, 0)
    await callback.answer("🔄 Поиск сброшен")

@dp.message(lambda m: m.text == "🔐 Админ-панель")
async def open_admin_panel(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("⛔ Нет доступа")
        return
    await message.answer("🔐 Админ-панель", reply_markup=admin_panel())

@dp.message(lambda m: m.text == "⬅️ Назад")
async def back_to_menu(message: Message):
    menu = admin_menu() if message.from_user.id == ADMIN_ID else main_menu()
    await message.answer("Главное меню", reply_markup=menu)

@dp.message(Command("cancel"))
async def cancel_handler(message: Message, state: FSMContext):
    await state.clear()
    menu = admin_menu() if message.from_user.id == ADMIN_ID else main_menu()
    await message.answer("✅ Действие отменено", reply_markup=menu)

async def main():
    await init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())