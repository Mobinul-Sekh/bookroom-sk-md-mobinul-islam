from concurrent.futures import ThreadPoolExecutor
from threading import Event, Lock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select, text
from sqlalchemy.orm import sessionmaker

from app.db import Base, get_db
from app.main import app
from app.models import Booking
from app.seed import seed


@pytest.fixture
def concurrent_client(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'concurrency.db'}",
        connect_args={"check_same_thread": False, "timeout": 3},
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with sessions() as db:
        seed(db)

    def override_get_db():
        with sessions() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client, engine, sessions
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def booking(start="10:00", end="11:00"):
    return {
        "room_id": 1, "creator_id": 1, "attendee_ids": [1],
        "start": f"2026-12-10T{start}:00", "end": f"2026-12-10T{end}:00",
    }


def test_concurrent_overlapping_bookings_are_serialized(concurrent_client):
    client, engine, sessions = concurrent_client
    second_begin = Event()
    first_read = Event()
    guard = Lock()
    begin_count = 0

    @event.listens_for(engine, "before_cursor_execute")
    def coordinate(conn, cursor, statement, parameters, context, executemany):
        nonlocal begin_count
        if statement == "BEGIN IMMEDIATE":
            with guard:
                begin_count += 1
                if begin_count == 2:
                    second_begin.set()
        elif "FROM bookings" in statement and not first_read.is_set():
            first_read.set()
            assert second_begin.wait(2), "Second request never attempted to acquire the write lock"

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(client.post, "/bookings", json=booking())
        assert first_read.wait(2), "First request never reached the conflict check"
        second = executor.submit(client.post, "/bookings", json=booking())
        responses = [first.result(timeout=5), second.result(timeout=5)]

    assert sorted(response.status_code for response in responses) == [201, 409]
    with sessions() as db:
        assert db.scalar(select(func.count()).select_from(Booking).where(
            Booking.room_id == 1, Booking.start >= "2026-12-10", Booking.start < "2026-12-11"
        )) == 1
    assert client.post("/bookings", json=booking("11:00", "12:00")).status_code == 201


def test_sqlite_lock_timeout_returns_retryable_error(concurrent_client):
    client, engine, _ = concurrent_client
    # Keep a separate connection's write lock until after the request times out.
    with engine.connect() as connection:
        connection.execute(text("PRAGMA busy_timeout = 100"))
        connection.execute(text("BEGIN IMMEDIATE"))
        with engine.connect() as other:
            other.execute(text("PRAGMA busy_timeout = 100"))
        response = client.post("/bookings", json=booking())
        assert response.status_code == 503
        assert response.headers["retry-after"] == "1"
        connection.rollback()
    assert client.post("/bookings", json=booking()).status_code == 201
