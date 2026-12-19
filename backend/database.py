from motor.motor_asyncio import AsyncIOMotorClient
from core.config import MONGO_URL

client = AsyncIOMotorClient(MONGO_URL)

meta_db = client["QMetrixMetaDB"]

db = client["side_project"]