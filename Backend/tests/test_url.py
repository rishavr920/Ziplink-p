import pytest
from app.models.url import Url

@pytest.mark.asyncio
async def test_shorten_url_success(client):
    """Verify URL shorten returns 201 Created and correct JSON payload."""
    response = await client.post("/api/shorten", json={
        "longUrl": "https://google.com",
        "isOneTime": False
    })
    assert response.status_code == 201
    data = response.json()
    assert data["originalUrl"] == "https://google.com"
    assert "shortCode" in data
    assert "shortUrl" in data
    assert "qrCode" in data
    assert data["isPasswordProtected"] is False
    assert data["isOneTime"] is False

@pytest.mark.asyncio
async def test_shorten_url_validation_failure(client):
    """Verify invalid URLs return 400 Bad Request (formatted via custom validation handler)."""
    response = await client.post("/api/shorten", json={
        "longUrl": "invalid-protocol-url.com",
        "isOneTime": False
    })
    assert response.status_code == 400
    data = response.json()
    assert data["error"] == "Validation failed"
    assert any("longUrl" in det for det in data["details"])

@pytest.mark.asyncio
async def test_redirect_endpoints(client):
    """Verify resolving redirection info and browser redirects work correctly."""
    shorten_response = await client.post("/api/shorten", json={
        "longUrl": "https://wikipedia.org",
        "isOneTime": False
    })
    assert shorten_response.status_code == 201
    code = shorten_response.json()["shortCode"]

    # Test GET /api/redirect/{code} (API endpoint)
    info_response = await client.get(f"/api/redirect/{code}")
    assert info_response.status_code == 200
    assert info_response.json()["redirect"] is True
    assert info_response.json()["url"] == "https://wikipedia.org"

    # Test GET /{code} (Browser redirect response)
    # Using follow_redirects=False to verify the HTTP header directly
    redirect_response = await client.get(f"/{code}", follow_redirects=False)
    assert redirect_response.status_code in (302, 307)
    assert redirect_response.headers["location"] == "https://wikipedia.org"

@pytest.mark.asyncio
async def test_password_protected_url(client):
    """Verify security controls around password protected links."""
    shorten_response = await client.post("/api/shorten", json={
        "longUrl": "https://github.com",
        "password": "securepassword123",
        "isOneTime": False
    })
    assert shorten_response.status_code == 201
    code = shorten_response.json()["shortCode"]

    # 1. Main redirect should throw 403 Forbidden to block direct redirect
    redirect_response = await client.get(f"/{code}")
    assert redirect_response.status_code == 403

    # 2. Redirect info API should indicate password requirement
    info_response = await client.get(f"/api/redirect/{code}")
    assert info_response.status_code == 200
    assert info_response.json()["requiresPassword"] is True
    assert info_response.json()["shortCode"] == code

    # 3. Verification with wrong password should return 401 Unauthorized
    verify_wrong = await client.post(f"/api/verify-password/{code}", json={
        "password": "wrongpassword"
    })
    assert verify_wrong.status_code == 401

    # 4. Verification with correct password should return original URL
    verify_correct = await client.post(f"/api/verify-password/{code}", json={
        "password": "securepassword123"
    })
    assert verify_correct.status_code == 200
    data = verify_correct.json()
    assert data["success"] is True
    assert data["originalUrl"] == "https://github.com"
