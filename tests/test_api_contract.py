"""API contract snapshot (P3-56).

The public contract (operations, parameters, request/response schemas and their fields) is
snapshotted in tests/contract/openapi_snapshot.json. Any change to it fails this test until the
snapshot is regenerated on purpose:

    UPDATE_API_SNAPSHOT=1 python -m pytest tests/test_api_contract.py

The frontend and external clients depend on this surface, so review the snapshot diff in the PR.
"""

import json
import os
from pathlib import Path

from fastapi.openapi.models import OpenAPI

from app.main import app

SNAPSHOT = Path(__file__).parent / "contract" / "openapi_snapshot.json"
METHODS = {"get", "post", "put", "patch", "delete"}


def _ref_name(schema: dict | None) -> str | None:
    if not schema:
        return None
    if "$ref" in schema:
        return schema["$ref"].rsplit("/", 1)[-1]
    if schema.get("type") == "array":
        return f"array<{_ref_name(schema.get('items')) or schema.get('items', {}).get('type')}>"
    if "anyOf" in schema:
        return "|".join(sorted(filter(None, (_ref_name(s) or s.get("type") for s in schema["anyOf"]))))
    return schema.get("type")


def _field_type(schema: dict) -> str:
    return _ref_name(schema) or "any"


def build_contract() -> dict:
    spec = app.openapi()
    operations = {}
    for path, ops in spec["paths"].items():
        for method, op in ops.items():
            if method not in METHODS:
                continue
            body = op.get("requestBody", {}).get("content", {})
            body_schema = next(iter(body.values()), {}).get("schema") if body else None
            responses = {}
            for code, resp in op.get("responses", {}).items():
                content = resp.get("content", {}).get("application/json", {})
                responses[code] = _ref_name(content.get("schema"))
            operations[f"{method.upper()} {path}"] = {
                "secured": bool(op.get("security")),
                "params": sorted(
                    f"{p['in']}:{p['name']}:{'required' if p.get('required') else 'optional'}"
                    for p in op.get("parameters", [])
                ),
                "body": _ref_name(body_schema),
                "responses": dict(sorted(responses.items())),
            }
    schemas = {}
    for name, schema in spec.get("components", {}).get("schemas", {}).items():
        required = set(schema.get("required", []))
        schemas[name] = {
            prop: f"{_field_type(defn)}{'' if prop in required else '?'}"
            for prop, defn in sorted(schema.get("properties", {}).items())
        }
    return {"operations": dict(sorted(operations.items())), "schemas": dict(sorted(schemas.items()))}


def test_api_contract_matches_snapshot():
    current = build_contract()
    if os.environ.get("UPDATE_API_SNAPSHOT") == "1":
        SNAPSHOT.write_text(json.dumps(current, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    expected = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    assert current == expected, "API contract changed; if intended run with UPDATE_API_SNAPSHOT=1"


def test_snapshot_covers_the_core_surface():
    ops = build_contract()["operations"]
    for key in ("POST /api/v1/auth/donor/login", "POST /api/v1/auth/refresh", "POST /api/v1/auth/logout",
                "POST /api/v1/blood-requests/", "POST /api/v1/certificates/generate"):
        assert key in ops


def _local_refs(value):
    if isinstance(value, dict):
        ref = value.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/"):
            yield ref
        for child in value.values():
            yield from _local_refs(child)
    elif isinstance(value, list):
        for child in value:
            yield from _local_refs(child)


def test_openapi_document_has_resolvable_references_and_unique_operation_ids():
    spec = app.openapi()
    OpenAPI.model_validate(spec)
    for ref in set(_local_refs(spec)):
        target = spec
        for token in ref[2:].split("/"):
            token = token.replace("~1", "/").replace("~0", "~")
            assert token in target, ref
            target = target[token]

    operation_ids = [
        operation["operationId"]
        for methods in spec["paths"].values()
        for method, operation in methods.items()
        if method in METHODS
    ]
    assert len(operation_ids) == len(set(operation_ids))


def test_openapi_declares_attachment_and_pagination_response_metadata():
    paths = app.openapi()["paths"]
    download = paths["/api/v1/certificates/download/{filename}"]["get"]["responses"]["200"]
    assert download["content"] == {
        "image/png": {"schema": {"type": "string", "format": "binary"}},
        "text/plain": {"schema": {"type": "string"}},
    }
    assert download["headers"]["Content-Disposition"]["schema"] == {"type": "string"}

    for status in ("pending", "ongoing"):
        page = paths[f"/api/v1/blood-requests/{status}"]["get"]["responses"]["200"]
        assert page["headers"]["X-Total-Count"]["schema"] == {"type": "integer", "minimum": 0}
        assert page["content"]["application/json"]["schema"]["items"] == {
            "$ref": "#/components/schemas/BloodRequestListResponse",
        }


def test_openapi_describes_the_bearer_token_and_real_json_login_endpoints():
    spec = app.openapi()
    schemes = spec["components"]["securitySchemes"]
    assert set(schemes) == {"HTTPBearer"}
    bearer = schemes["HTTPBearer"]
    assert bearer["type"] == "http"
    assert bearer["scheme"] == "bearer"
    assert bearer["bearerFormat"] == "JWT"
    assert "flows" not in bearer

    for role in ("donor", "admin"):
        path = f"/api/v1/auth/{role}/login"
        login = spec["paths"][path]["post"]
        assert path in bearer["description"]
        assert not login.get("security")
        assert "application/json" in login["requestBody"]["content"]

    certificate = spec["paths"]["/api/v1/certificates/download/{filename}"]["get"]
    public_request = spec["paths"]["/api/v1/blood-requests/"]["post"]
    assert certificate["security"] == [{"HTTPBearer": []}]
    assert not public_request.get("security")


async def test_protected_route_preserves_bearer_rejection_details(client):
    url = "/api/v1/certificates/download/example_certificate.png"
    for authorization, detail in (
        (None, "Not authenticated"),
        ("Basic invalid", "Not authenticated"),
        ("Bearer", "Invalid or expired token"),
        ("bEaReR invalid", "Invalid or expired token"),
    ):
        headers = {} if authorization is None else {"Authorization": authorization}
        response = await client.get(url, headers=headers)
        assert response.status_code == 401
        assert response.json()["detail"] == detail
        assert response.headers["www-authenticate"] == "Bearer"
