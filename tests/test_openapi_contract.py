import json
from pathlib import Path

from backend.app.main import app
from openapi_spec_validator import validate

SPEC_PATH = Path(__file__).resolve().parents[1] / "backend" / "openapi.json"


def _resolve_local_refs(spec):
    refs = []

    def walk(value):
        if isinstance(value, dict):
            if "$ref" in value:
                refs.append(value["$ref"])
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(spec)
    for ref in refs:
        assert ref.startswith("#/"), f"External or invalid reference is not bundled: {ref}"
        target = spec
        for token in ref.removeprefix("#/").split("/"):
            target = target[token.replace("~1", "/").replace("~0", "~")]


def test_supplied_openapi_is_valid_json_with_resolved_refs():
    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    assert spec["openapi"] == "3.0.0"
    assert spec["info"]["version"] == "1.1.0"
    _resolve_local_refs(spec)
    validate(spec)


def test_fastapi_routes_and_parameters_match_contract():
    contract = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    generated = app.openapi()
    assert generated["openapi"] == contract["openapi"]
    validate(generated)
    for path, operations in contract["paths"].items():
        assert path in generated["paths"]
        for method, operation in operations.items():
            actual = generated["paths"][path][method]
            expected_params = {p["name"] for p in operation.get("parameters", [])}
            actual_params = {p["name"] for p in actual.get("parameters", [])}
            assert actual_params == expected_params, f"{method.upper()} {path} parameters differ"
            assert set(actual["responses"]) == set(operation["responses"]), f"{method.upper()} {path} response codes differ"
    for schema_name, contract_schema in contract["components"]["schemas"].items():
        actual_schema = generated["components"]["schemas"][schema_name]
        assert set(actual_schema.get("properties", {})) == set(contract_schema.get("properties", {})), schema_name
        assert set(actual_schema.get("required", [])) == set(contract_schema.get("required", [])), schema_name
    assert "AlertApiKey" in generated["components"]["securitySchemes"]
    assert generated["paths"]["/api/alerts"]["post"]["security"] == [{"AlertApiKey": []}]
    assert "201" in generated["paths"]["/api/alerts"]["post"]["responses"]


def test_prediction_contract_requires_every_model_feature():
    schema = app.openapi()["components"]["schemas"]["PredictionRequest"]
    required = set(schema["required"])
    assert {"rainMm", "temperatureMeanC", "relativeHumidityMeanPct", "riverDischargeM3s", "soilMoisture0To100cmM3m3"} <= required
