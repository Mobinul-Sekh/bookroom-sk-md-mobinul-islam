from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..models import Booking, Room, User
from ..schemas import RoomIn, RoomOut, SuggestSlotsIn, SuggestSlotsOut
from ..scheduling import overlaps

IST = ZoneInfo("Asia/Kolkata")

router = APIRouter(prefix="/rooms", tags=["rooms"])


@router.get("", response_model=list[RoomOut])
def list_rooms(db: Session = Depends(get_db)):
    return db.scalars(select(Room).order_by(Room.id)).all()


@router.get("/{room_id}", response_model=RoomOut)
def get_room(room_id: int, db: Session = Depends(get_db)):
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")
    return room


@router.post("", response_model=RoomOut, status_code=201)
def create_room(payload: RoomIn, db: Session = Depends(get_db)):
    room = Room(name=payload.name, capacity=payload.capacity)
    db.add(room)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A room with that name already exists")
    return room


@router.post("/{room_id}/suggest", response_model=SuggestSlotsOut)
def suggest_slots(room_id: int, payload: SuggestSlotsIn, db: Session = Depends(get_db)):
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")
    requester = db.get(User, payload.requester_id)
    if requester is None:
        raise HTTPException(status_code=404, detail="Requester not found")
    attendee_ids = set(payload.attendee_ids)
    users = db.scalars(select(User.id).where(User.id.in_(attendee_ids))).all()
    if len(users) != len(attendee_ids):
        raise HTTPException(status_code=400, detail="Unknown attendee")
    if room.name == "Board Room" and requester.role == "intern":
        raise HTTPException(status_code=403, detail="Interns cannot book the Board Room")
    if payload.date.weekday() >= 5:
        return {"slots": []}

    # Stored datetimes are naive office-local times in the existing application.
    day_start = datetime.combine(payload.date, time(9, 30))
    day_end = datetime.combine(payload.date, time(18, 30))
    buffer = timedelta(minutes=15)
    bookings = db.scalars(
        select(Booking)
        .options(selectinload(Booking.attendees))
        .where(Booking.start < day_end + buffer, Booking.end > day_start - buffer)
    ).all()
    people = attendee_ids | {requester.id}
    duration = timedelta(minutes=payload.duration_minutes)
    lunch_start = datetime.combine(payload.date, time(13))
    lunch_end = datetime.combine(payload.date, time(14))
    slots = []
    start = day_start
    while start + duration <= day_end and len(slots) < 3:
        end = start + duration
        room_end = end + (buffer if duration > timedelta(minutes=60) else timedelta())
        lunch_conflict = duration > timedelta(minutes=30) and overlaps(start, end, lunch_start, lunch_end)
        conflict = False
        for booking in bookings:
            booking_buffer = buffer if booking.end - booking.start > timedelta(minutes=60) else timedelta()
            room_conflict = booking.room_id == room.id and overlaps(
                start, room_end, booking.start, booking.end + booking_buffer
            )
            booking_people = {booking.creator_id} | {person.id for person in booking.attendees}
            person_conflict = bool(people & booking_people) and overlaps(start, end, booking.start, booking.end)
            if room_conflict or person_conflict:
                conflict = True
                break
        if not lunch_conflict and not conflict:
            slots.append({"start": start.replace(tzinfo=IST), "end": end.replace(tzinfo=IST)})
        start += buffer
    return {"slots": slots}
