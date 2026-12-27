import sys
import os
from pathlib import Path

# Add the backend directory to Python path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

import pytest
from fastapi.testclient import TestClient
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import MongoClient
from typing import Generator, AsyncGenerator
import asyncio

from main import app
from core.config import get_settings
from core.database import Database, get_database
from core.ratelimit import limiter

settings = get_settings()

# Test database name
TEST_DATABASE_NAME = "recipe_app_test"


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="function")
def test_db():
    """Create a test database and clean it up after each test."""
    client = MongoClient(settings.MONGO_DB_URL)
    db = client[TEST_DATABASE_NAME]
    
    # Clean all collections before test
    collection_names = db.list_collection_names()
    for collection_name in collection_names:
        db[collection_name].delete_many({})
    
    yield db
    
    # Clean all collections after test
    collection_names = db.list_collection_names()
    for collection_name in collection_names:
        db[collection_name].delete_many({})
    
    client.close()


@pytest.fixture(scope="function")
def test_app(test_db):
    """Override the get_database dependency to use test database."""
    motor_client = None

    # Motor binds to the running event loop, so the client has to be created inside the app's loop.
    async def override_get_database():
        nonlocal motor_client
        if motor_client is None:
            motor_client = AsyncIOMotorClient(settings.MONGO_DB_URL)
        return motor_client[TEST_DATABASE_NAME]
    
    limiter.reset()
    app.dependency_overrides[get_database] = override_get_database
    
    yield app
    
    app.dependency_overrides.clear()
    if motor_client is not None:
        motor_client.close()


@pytest.fixture(scope="function")
def client(test_app) -> Generator:
    """Create a test client for the FastAPI app."""
    with TestClient(test_app) as test_client:
        yield test_client


@pytest.fixture(scope="function")
def clean_db(test_db):
    """Ensure database is clean before test."""
    collection_names = test_db.list_collection_names()
    for collection_name in collection_names:
        test_db[collection_name].delete_many({})
    yield
