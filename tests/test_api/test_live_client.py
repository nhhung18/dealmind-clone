import pytest


@pytest.mark.asyncio
async def test_root_redirects_to_scenario_workshop(client):
    # Trang gốc trỏ về xưởng cây kịch bản — đây là trang lead vào xem và duyệt.
    # Trang live vẫn ở /live/, kiểm ở test dưới.
    response = await client.get("/")
    assert response.status_code == 307
    assert response.headers["location"] == "/scenario/"


@pytest.mark.asyncio
async def test_live_client_is_served(client):
    page = await client.get("/live/")
    assert page.status_code == 200
    assert "SalesCoach Live" in page.text


@pytest.mark.asyncio
async def test_js_modules_have_javascript_mime(client):
    # Sai MIME (text/plain) thì trình duyệt từ chối <script type="module">
    for name in ["app.js", "vision.js", "audio.js", "persona.js", "offline.js", "clock.js"]:
        response = await client.get(f"/live/{name}")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/javascript")
