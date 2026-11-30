import io
import zipfile

BAD_PY = '''import os
import json


def run(items=[]):
    try:
        return json.dumps(items)
    except:
        return None


PASSWORD = "supersecret123"
'''


def make_zip(files: dict[str, str | bytes], root: str | None = "proj") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in files.items():
            zf.writestr(f"{root}/{name}" if root else name, data)
    return buf.getvalue()


def upload(client, pid, data: bytes, name="p.zip"):
    return client.post(f"/api/v1/projects/{pid}/versions", files={"file": (name, data, "application/zip")})


def new_project(client):
    return client.post("/api/v1/projects", json={"name": "Demo"}).json()["id"]


def test_full_flow_with_individual_approval(client):
    pid = new_project(client)
    r = upload(client, pid, make_zip({"app.py": BAD_PY, ".env": "KEY=abc", "readme.md": "# hi"}))
    assert r.status_code == 202
    vid = r.json()["id"]

    v = client.get(f"/api/v1/versions/{vid}").json()
    assert v["status"] == "ready", v
    assert ".env" not in [f["path"] for f in v["files"]]  # segredos nunca entram

    sugs = client.get(f"/api/v1/versions/{vid}/suggestions").json()
    rules = {s["rule"] for s in sugs}
    assert {"py-bare-except", "py-mutable-default", "hardcoded-secret", "py-unused-import"} <= rules
    assert all(s["status"] == "pending" for s in sugs)

    bare = next(s for s in sugs if s["rule"] == "py-bare-except")
    unused = next(s for s in sugs if s["rule"] == "py-unused-import")
    secret = next(s for s in sugs if s["rule"] == "hardcoded-secret")

    assert client.post(f"/api/v1/suggestions/{secret['id']}/approve").status_code == 409  # só alerta
    assert client.post(f"/api/v1/suggestions/{bare['id']}/approve").json()["status"] == "approved"
    assert client.post(f"/api/v1/suggestions/{unused['id']}/reject").json()["status"] == "rejected"

    # Aprovação individual preservada; exportação aguarda validação aprovada.
    assert client.get(f"/api/v1/versions/{vid}/export").status_code == 409


def test_new_version_only_analyzes_changes_and_keeps_rejections(client):
    pid = new_project(client)
    v1 = upload(client, pid, make_zip({"a.py": BAD_PY, "b.py": "import sys\n"})).json()["id"]
    sugs = client.get(f"/api/v1/versions/{v1}/suggestions").json()
    unused = next(s for s in sugs if s["rule"] == "py-unused-import" and s["file_path"] == "a.py")
    client.post(f"/api/v1/suggestions/{unused['id']}/reject")

    # v2: a.py muda (comentário extra), b.py idêntico
    v2 = upload(client, pid, make_zip({"a.py": BAD_PY + "# x\n", "b.py": "import sys\n"})).json()["id"]
    detail = client.get(f"/api/v1/versions/{v2}").json()
    assert detail["status"] == "ready"
    assert detail["stats"]["modified"] == 1 and detail["stats"]["unchanged"] == 1
    s2 = client.get(f"/api/v1/versions/{v2}/suggestions").json()
    assert {s["file_path"] for s in s2} == {"a.py"}  # b.py não foi reanalisado
    again = next(s for s in s2 if s["rule"] == "py-unused-import")
    assert again["status"] == "rejected"  # rejeição lembrada


def test_zip_slip_is_blocked(client):
    pid = new_project(client)
    data = make_zip({"../evil.py": "print(1)"}, root=None)
    vid = upload(client, pid, data).json()["id"]
    v = client.get(f"/api/v1/versions/{vid}").json()
    assert v["status"] == "failed"
    assert "Zip Slip" in v["error"]


def test_rejects_non_zip(client):
    pid = new_project(client)
    assert upload(client, pid, b"nope", name="x.txt").status_code == 400
    vid = upload(client, pid, b"not a zip", name="x.zip").json()["id"]
    assert client.get(f"/api/v1/versions/{vid}").json()["status"] == "failed"


def test_stale_when_original_changed(client):
    from app.core.config import settings
    from app.services.storage import version_dir

    pid = new_project(client)
    vid = upload(client, pid, make_zip({"a.py": BAD_PY})).json()["id"]
    bare = next(s for s in client.get(f"/api/v1/versions/{vid}/suggestions").json()
                if s["rule"] == "py-bare-except")
    client.post(f"/api/v1/suggestions/{bare['id']}/approve")
    p = version_dir(pid, vid) / "a.py"
    p.write_text(p.read_text() + "\n# alterado por fora\n")  # arquivo muda após a análise
    run = client.post(f"/api/v1/versions/{vid}/validate")
    assert run.status_code == 200 and run.json()["status"] == "failed"
    assert client.get(f"/api/v1/versions/{vid}/export").status_code == 409
    s = client.get(f"/api/v1/versions/{vid}/suggestions", params={"status": "stale"}).json()
    assert [x["id"] for x in s] == [bare["id"]]
    assert settings.STORAGE_DIR.exists()
