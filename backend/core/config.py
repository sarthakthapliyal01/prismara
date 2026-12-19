import os

from dotenv import load_dotenv

load_dotenv()

MONGO_URL = (
    os.getenv("MONGO_URL")
    or os.getenv("mongodb_url")
    or os.getenv("MONGODB_URL")
    or os.getenv("MONGO_URI")
    or os.getenv("mongodb_uri")
)

ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "")

AUTO_SYNC_ENABLED=os.getenv("AUTO_SYNC_ENABLED","true")
AUTO_SYNC_INTERVAL_HOURS=os.getenv("AUTO_SYNC_INTERVAL_HOURS","6")
