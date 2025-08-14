import os
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI")
DATABASE_NAME = os.getenv("DB_NAME")

class MongoRepo:
    """
    A repository class for handling MongoDB connection.
    This pattern ensures we have one client instance across the application.
    """
    client: AsyncIOMotorClient = None
    db = None


db_repo = MongoRepo()


async def connect_to_mongo():
    """ 
    Connect to MongoDB and create a database instance.
    """
    try:
        db_repo.client = AsyncIOMotorClient(MONGODB_URI)
        db_repo.db = db_repo.client[DATABASE_NAME]
        print(f"Connected to MongoDB: {DATABASE_NAME}")
    except Exception as e:
        print(f"Error connecting to MongoDB: {e}")

async def close_mongo_connection():
    """
    Close the MongoDB connection.
    """
    try:
        db_repo.client.close()
        print("MongoDB connection closed.")
    except Exception as e:
        print(f"Error closing MongoDB connection: {e}")

    