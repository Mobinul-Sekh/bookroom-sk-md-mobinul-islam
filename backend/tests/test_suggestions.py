import pytest


DAY = "2026-12-10"


def suggest(client, **overrides):
    payload = {"requester_id": 1, "attendee_ids": [], "duration_minutes": 30, "date": DAY}
    payload.update(overrides)
    return client.post("/rooms/1/suggest", json=payload)


def book(client, room, start, end, creator=2, attendees=None):
    response = client.post("/bookings", json={
        "room_id": room, "creator_id": creator, "attendee_ids": attendees or [],
        "start": f"{DAY}T{start}:00", "end": f"{DAY}T{end}:00",
    })
    assert response.status_code == 201


def starts(response):
    assert response.status_code == 200
    return [slot["start"] for slot in response.json()["slots"]]


def test_empty_day_returns_first_three_quarter_hour_slots_in_ist(client):
    response = suggest(client, duration_minutes=45)
    assert response.json() == {"slots": [
        {"start": f"{DAY}T09:30:00+05:30", "end": f"{DAY}T10:15:00+05:30"},
        {"start": f"{DAY}T09:45:00+05:30", "end": f"{DAY}T10:30:00+05:30"},
        {"start": f"{DAY}T10:00:00+05:30", "end": f"{DAY}T10:45:00+05:30"},
    ]}


def test_room_and_people_conflicts_across_rooms_include_requester(client):
    book(client, 1, "09:30", "10:00", creator=3)
    book(client, 2, "10:00", "10:30", creator=1)
    book(client, 3, "10:30", "11:00", creator=3, attendees=[2])
    assert starts(suggest(client, attendee_ids=[2])) == [
        f"{DAY}T11:00:00+05:30", f"{DAY}T11:15:00+05:30", f"{DAY}T11:30:00+05:30"
    ]


def test_existing_long_meeting_buffer_blocks_room_but_not_attendees(client):
    book(client, 1, "09:30", "10:45", creator=2)
    assert starts(suggest(client))[0] == f"{DAY}T11:00:00+05:30"
    assert starts(client.post("/rooms/3/suggest", json={
        "requester_id": 2, "attendee_ids": [], "duration_minutes": 15, "date": DAY,
    }))[0] == f"{DAY}T10:45:00+05:30"


def test_new_long_meeting_buffer_cannot_overlap_next_booking(client):
    book(client, 1, "10:45", "11:15", creator=2)
    assert starts(suggest(client, duration_minutes=75))[0] == f"{DAY}T11:15:00+05:30"


def test_lunch_rule_and_half_open_boundaries(client):
    book(client, 1, "09:30", "12:30", creator=2)
    assert starts(suggest(client, duration_minutes=30))[0] == f"{DAY}T12:45:00+05:30"
    assert starts(suggest(client, duration_minutes=45))[0] == f"{DAY}T14:00:00+05:30"


def test_buffer_may_end_after_office_hours_and_fewer_slots_returned(client):
    book(client, 1, "09:30", "17:00", creator=2)
    assert starts(suggest(client, duration_minutes=75)) == [f"{DAY}T17:15:00+05:30"]
    assert starts(suggest(client, duration_minutes=90)) == []


def test_weekend_returns_no_slots(client):
    assert suggest(client, date="2026-12-12").json() == {"slots": []}


def test_board_room_restricts_intern_requester_but_not_attendee(client):
    payload = {"requester_id": 4, "attendee_ids": [], "duration_minutes": 30, "date": DAY}
    assert client.post("/rooms/2/suggest", json=payload).status_code == 403
    payload.update(requester_id=1, attendee_ids=[4])
    assert client.post("/rooms/2/suggest", json=payload).status_code == 200


@pytest.mark.parametrize("duration", [0, 16, 255, 241, 15.5, "30"])
def test_invalid_durations_are_rejected(client, duration):
    assert suggest(client, duration_minutes=duration).status_code == 422


def test_unknown_room_requester_and_attendee(client):
    payload = {"requester_id": 1, "attendee_ids": [], "duration_minutes": 30, "date": DAY}
    assert client.post("/rooms/99/suggest", json=payload).status_code == 404
    assert suggest(client, requester_id=99).status_code == 404
    assert suggest(client, attendee_ids=[99]).status_code == 400
