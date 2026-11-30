import os

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

DB_USER_NAME = os.getenv("DB_USER_NAME", "")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "27017")

credentials = f"{DB_USER_NAME}:{DB_PASSWORD}"
uri = f"mongodb://{credentials}@{DB_HOST}:{DB_PORT}"

client = MongoClient(uri)

db = client.busca_db
lessons_collection = db["lessons"]
processed_events_collection = db["processed_events"]
