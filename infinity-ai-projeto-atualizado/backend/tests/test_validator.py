from tests.test_flow import make_zip, new_project, upload


def test_validation_history_and_export_gate(client):
    project_id = new_project(client)
    version_id = upload(client, project_id, make_zip({"app.py": "print('ok')\n"})).json()["id"]

    assert client.get(f"/api/v1/versions/{version_id}/export").status_code == 409
    response = client.post(f"/api/v1/versions/{version_id}/validate")
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "blocked"  # Não há testes Python neste ZIP.
    assert result["summary"]["total"] == 3
    assert any(check["name"].startswith("Sintaxe") and check["status"] == "passed"
               for check in result["summary"]["checks"])
    assert client.get(f"/api/v1/versions/{version_id}/validations").json()[0]["id"] == result["id"]
    assert client.get(f"/api/v1/versions/{version_id}/export").status_code == 409


def test_validator_reports_syntax_errors(client):
    project_id = new_project(client)
    version_id = upload(client, project_id, make_zip({"broken.py": "def broken(\n"})).json()["id"]
    result = client.post(f"/api/v1/versions/{version_id}/validate").json()
    syntax = next(check for check in result["summary"]["checks"] if check["name"].startswith("Sintaxe"))
    assert syntax["status"] == "failed"
    assert any(finding.get("file") == "broken.py" for finding in result["summary"]["findings"])
