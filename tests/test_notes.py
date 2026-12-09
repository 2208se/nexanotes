def test_health(client):
    assert client.get("/health").get_json() == {"status": "ok"}


def test_create_and_get(client):
    r = client.post("/notes", json={"title": "Réunion", "body": "Ordre du jour"})
    assert r.status_code == 201
    note_id = r.get_json()["id"]
    assert client.get(f"/notes/{note_id}").get_json()["title"] == "Réunion"


def test_title_required(client):
    assert client.post("/notes", json={"body": "sans titre"}).status_code == 400


def test_not_found(client):
    assert client.get("/notes/999").status_code == 404


def test_search(client):
    client.post("/notes", json={"title": "Courses"})
    client.post("/notes", json={"title": "Cours DevSecOps"})
    client.post("/notes", json={"title": "Sport"})
    titles = [n["title"] for n in client.get("/notes/search?q=Cour").get_json()]
    assert titles == ["Courses", "Cours DevSecOps"]


def test_import_yaml(client):
    payload = "- title: Note A\n  body: texte\n- title: Note B\n"
    r = client.post("/notes/import", data=payload)
    assert r.status_code == 201
    assert r.get_json() == {"imported": 2}
    assert len(client.get("/notes").get_json()) == 2

def test_search_prevents_sql_injection(client):
    client.post("/notes", json={"title": "Private note"})
    client.post("/notes", json={"title": "Another note"})

    response = client.get("/notes/search?q=x%27%20OR%20%271%27%3D%271")

    assert response.status_code == 200
    assert response.get_json() == []



def test_import_invalid_yaml(client):
    response = client.post(
        "/notes/import",
        data="title: [invalid yaml",
    )

    assert response.status_code == 400


def test_security_headers(client):
    response = client.get("/health")

    assert response.headers["Content-Security-Policy"] == "default-src 'self'"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
