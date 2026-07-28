from dotenv import load_dotenv
import os

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")

DB_HOST = "localhost"
DB_PORT = 1433
DB_NAME = "bot_car"
DB_USER = "postgres"
DB_PASSWORD = "1911261722662"
