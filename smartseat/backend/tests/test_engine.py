import engine as E

CFG = E.DEFAULTS
T = [dict(id=1, seats=2), dict(id=2, seats=4), dict(id=3, seats=6)]


def r(id, table, start, party, status="booked", date="2026-12-11"):
    return dict(id=id, table_id=table, date=date, start=start, dur=E.dur_for(party, CFG), status=status, party=party, name=f"G{id}")


def test_fits_wastes_at_most_two_seats():
    assert E.fits(2, 2) and E.fits(4, 2) and not E.fits(6, 2) and not E.fits(2, 3)


def test_busy_respects_dining_time_and_buffer():
    resv = [r(1, 1, 20 * 60, 2)]  # 8:00-9:30 + 10 min reset
    assert E.table_busy(resv, 1, "2026-12-11", 21 * 60 + 35, 90, CFG)      # 9:35 overlaps the reset
    assert not E.table_busy(resv, 1, "2026-12-11", 21 * 60 + 40, 90, CFG)  # 9:40 is fine
    assert not E.table_busy(resv, 1, "2026-12-12", 20 * 60, 90, CFG)      # other day


def test_cancelled_booking_frees_the_table():
    resv = [r(1, 1, 20 * 60, 2, status="cancelled")]
    assert not E.table_busy(resv, 1, "2026-12-11", 20 * 60, 90, CFG)


def test_queue_is_served_in_order_and_pushes_later_parties_back():
    resv = [r(1, 1, 19 * 60, 2, status="seated")]  # 2-top busy until 8:40
    q = [dict(id=10, party=2, joined=1, eta=0, status="waiting"), dict(id=11, party=2, joined=2, eta=0, status="waiting")]
    V, res = E.place_queue(T, resv, q, 20 * 60, CFG)
    assert res[10]["pos"] == 1 and res[10]["t"] == 20 * 60 and res[10]["table"] == 2  # 4-top free now
    assert res[11]["t"] == 20 * 60 + 40 and res[11]["table"] == 1                     # waits for the 2-top


def test_forecast_marks_unreachable_slots_and_plan_picks_shortest_wait():
    resv = [r(1, 1, 19 * 60, 2, status="seated"), r(2, 2, 19 * 60, 4, status="seated")]
    V, _ = E.place_queue(T, resv, [], 20 * 60, CFG)
    fc = E.forecast(T, V, 2, 30, 20 * 60, CFG)
    assert fc[0]["a"] == 20 * 60 and not fc[0]["reach"]
    plan = E.plan_visit(fc, 30, 20 * 60)
    assert plan["wait"] == min(f["wait"] for f in fc if f["reach"] and f["wait"] is not None)
    assert plan["leave"] == plan["arrive"] - 30


def test_desk_shows_held_then_late():
    t = dict(id=1, seats=2)
    resv = [r(1, 1, 20 * 60 + 30, 2)]
    assert E.desk_info(t, resv, 20 * 60, CFG)["state"] == "held"
    assert E.desk_info(t, resv, 20 * 60 + 40, CFG)["state"] == "late"
    assert E.desk_info(t, resv, 19 * 60, CFG)["state"] == "free"


def test_clock_transitions():
    assert E.transition(r(1, 1, 20 * 60, 2), 20 * 60 + 16, CFG) == "no_show"
    assert E.transition(r(1, 1, 20 * 60, 2, status="seated"), 21 * 60 + 30, CFG) == "done"
    assert E.transition(r(1, 1, 20 * 60, 2), 20 * 60 + 15, CFG) is None
