from tests.test_flow import BAD_PY, make_zip, new_project, upload


def score(client, vid):
    return client.get(f"/api/v1/versions/{vid}/score").json()


def test_score_does_not_count_approved_fixes_until_validation_passes(client):
    pid = new_project(client)
    vid = upload(client, pid, make_zip({"bad.py": BAD_PY, "ok.py": "x = 1\n"})).json()["id"]
    cur = score(client, vid)["current"]
    assert 0 < cur["score"] < 100
    assert cur["score_after"] == cur["score"]  # nada aprovado ainda
    assert cur["issues"] >= 2 and cur["worst_files"][0]["path"] == "bad.py"

    sugs = client.get(f"/api/v1/versions/{vid}/suggestions").json()
    bare = next(s for s in sugs if s["replacement"] is not None)
    client.post(f"/api/v1/suggestions/{bare['id']}/approve")
    after = score(client, vid)["current"]
    assert after["score"] == cur["score"]  # a nota atual não muda
    assert after["score_after"] == after["score"]  # aprovação ainda não comprova que funciona
    assert after["approved_fixes"] == 1
    assert after["validation_status"] is None


def test_clean_project_scores_100_and_history_tracks_versions(client):
    pid = new_project(client)
    v1 = upload(client, pid, make_zip({"bad.py": BAD_PY})).json()["id"]
    v2 = upload(client, pid, make_zip({"bad.py": "x = 1\n"})).json()["id"]
    data = score(client, v2)
    assert data["current"]["score"] == 100
    assert [h["number"] for h in data["history"]] == [1, 2]
    assert data["history"][0]["score"] < data["history"][1]["score"]
    assert score(client, v1)["current"]["score"] < 100


def test_unchanged_file_inherits_findings(client):
    pid = new_project(client)
    upload(client, pid, make_zip({"bad.py": BAD_PY}))
    v2 = upload(client, pid, make_zip({"bad.py": BAD_PY, "new.py": "y = 2\n"})).json()["id"]
    data = score(client, v2)["current"]
    assert data["issues"] >= 2  # herdou os achados do arquivo inalterado
    assert data["score"] < 100
