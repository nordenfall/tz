import json
from urllib.request import urlopen


def test_proxy_root_opens_swagger_ui():
    with urlopen("http://localhost/", timeout=5) as response:
        assert response.geturl() == "http://localhost/docs"
        html = response.read()

    assert b"swagger-ui" in html.lower()
    assert b"/openapi.json" in html


def test_proxy_serves_openapi():
    with urlopen("http://localhost/openapi.json", timeout=5) as response:
        schema = json.load(response)

    assert schema["openapi"]
    assert "paths" in schema
