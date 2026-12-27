import pytest
from unittest.mock import AsyncMock
from fastapi.testclient import TestClient
from services.ai_service import get_ai_service
from tests.utils import create_test_recipe_data, register_and_login

PAYLOAD = {"message": "https://www.youtube.com/watch?v=abc"}


@pytest.fixture
def ai_service(test_app):
    service = AsyncMock()
    service.analyze_video_and_update_recipe.return_value = True
    test_app.dependency_overrides[get_ai_service] = lambda: service
    return service


async def create_recipe(client: TestClient) -> tuple:
    auth_data = await register_and_login(client)
    response = client.post(
        "/api/v1/recipes/",
        json=create_test_recipe_data(visibility="public"),
        headers=auth_data["headers"]
    )
    return response.json()["_id"], auth_data["headers"]


@pytest.mark.integration
async def test_analyze_video_owner(client: TestClient, clean_db, ai_service):
    """Test the author can run video analysis on their recipe."""
    recipe_id, headers = await create_recipe(client)
    
    response = client.post(f"/api/v1/agent/analyze-video/{recipe_id}", json=PAYLOAD, headers=headers)
    
    assert response.status_code == 200
    assert response.json()["status"] == "success"
    ai_service.analyze_video_and_update_recipe.assert_awaited_once_with(recipe_id, PAYLOAD["message"])


@pytest.mark.integration
async def test_analyze_video_not_owner(client: TestClient, clean_db, ai_service):
    """Test another user cannot overwrite the recipe through video analysis."""
    recipe_id, _ = await create_recipe(client)
    other = await register_and_login(client)
    
    response = client.post(f"/api/v1/agent/analyze-video/{recipe_id}", json=PAYLOAD, headers=other["headers"])
    
    assert response.status_code == 403
    ai_service.analyze_video_and_update_recipe.assert_not_awaited()


@pytest.mark.integration
async def test_analyze_video_missing_recipe(client: TestClient, clean_db, ai_service):
    """Test analysis of a missing recipe fails before calling the AI."""
    auth_data = await register_and_login(client)
    
    response = client.post(
        "/api/v1/agent/analyze-video/000000000000000000000000",
        json=PAYLOAD,
        headers=auth_data["headers"]
    )
    
    assert response.status_code == 404
    ai_service.analyze_video_and_update_recipe.assert_not_awaited()
