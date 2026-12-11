BOOK = dict(name="Riya Deshmukh", phone="98220 12345", party=2, date="2026-12-11", time=21 * 60 + 30, table_id=3)


def test_meta_and_seed(client):
    m = client.get("/api/meta").get_json()
    assert len(m["tables"]) == 14 and m["clock"]["now"] == 20 * 60 + 10 and len(m["dates"]) == 7


def test_booking_lands_on_the_desk_and_cannot_be_double_booked(client):
    r = client.post("/api/reservations", json=BOOK)
    assert r.status_code == 201
    code = r.get_json()["reservation"]["code"]
    again = client.post("/api/reservations", json={**BOOK, "name": "Someone Else"})
    assert again.status_code == 409 and "just taken" in again.get_json()["error"]
    snap = client.get("/api/host/snapshot").get_json()
    assert any(u["code"] == code and u["isnew"] for u in snap["upcoming"])
    assert next(t for t in snap["tables"] if t["id"] == 3)["isnew"]
    assert snap["ai"]["head"].startswith("New booking: Riya Deshmukh")
    tables = client.get("/api/availability/tables?party=2&date=2026-12-11&time=1290").get_json()["tables"]
    assert next(t for t in tables if t["id"] == 3)["state"] == "taken"


def test_validation(client):
    assert client.post("/api/reservations", json={**BOOK, "name": "R"}).status_code == 422
    assert client.post("/api/reservations", json={**BOOK, "phone": "12"}).status_code == 422
    assert client.post("/api/reservations", json={**BOOK, "time": 20 * 60}).status_code == 409   # too soon
    assert client.post("/api/reservations", json={**BOOK, "table_id": 7}).status_code == 422     # 6-top for 2
    assert client.get("/api/availability?party=8&date=2026-12-11").status_code == 422


def test_cancel_frees_table_and_flags_opportunity(client):
    snap = client.get("/api/host/snapshot").get_json()
    kapoor = next(u for u in snap["upcoming"] if u["name"] == "Kapoor")
    r = client.post(f"/api/reservations/{kapoor['code']}/cancel", json={"by": "guest"})
    assert r.status_code == 200 and r.get_json()["reservation"]["status"] == "cancelled"
    ai = client.get("/api/host/snapshot").get_json()["ai"]
    assert any("Sharma" in line and "T7" in line for line in ai["ops"])
    assert client.post(f"/api/reservations/{kapoor['code']}/cancel").status_code == 409


def test_live_wait_and_remote_queue(client):
    w = client.get("/api/wait?party=2&travel=20").get_json()
    assert w["plan"] and w["plan"]["arrive"] >= w["clock"]["now"] + 20
    j = client.post("/api/queue", json=dict(name="Aditya Rane", phone="9822012345", party=2, eta=w["plan"]["arrive"]))
    assert j.status_code == 201
    e = j.get_json()["entry"]
    assert e["pos"] == 4 and e["remote"]
    assert client.get("/api/wait?party=2&travel=20").get_json()["ahead"] == 4
    assert client.post(f"/api/queue/{e['id']}/leave", json={"by": "guest"}).status_code == 200


def test_seat_walkin_and_clock_no_show(client):
    q = client.get("/api/queue").get_json()["queue"]
    khan = next(x for x in q if x["name"] == "Khan")
    assert khan["ready_now"]
    assert client.post(f"/api/queue/{khan['id']}/seat").status_code == 200
    sharma = next(x for x in q if x["name"] == "Sharma")
    assert client.post(f"/api/queue/{sharma['id']}/seat").status_code == 409  # no 6-top free yet
    client.post("/api/clock/step", json={"minutes": 15})
    client.post("/api/clock/step", json={"minutes": 15})  # 8:40: Rao (8:20) is past the 15-min grace
    feed = client.get("/api/events").get_json()["events"]
    assert any("No-show: Rao" in e["text"] for e in feed)


def test_reset(client):
    client.post("/api/reservations", json=BOOK)
    client.post("/api/demo/reset")
    assert not any(u["isnew"] for u in client.get("/api/host/snapshot").get_json()["upcoming"])
