import { useEffect, useState } from "react";
import { createBooking, getUsers, suggestSlots } from "../api.js";
import { formatTime } from "../dates.js";

const DURATIONS = Array.from({ length: 16 }, (_, index) => (index + 1) * 15);

export default function SlotFinder({ initialDate, rooms, roomsLoading, roomsError, onBooked }) {
  const [users, setUsers] = useState([]);
  const [usersLoading, setUsersLoading] = useState(true);
  const [usersError, setUsersError] = useState("");
  const [criteria, setCriteria] = useState({
    roomId: "", requesterId: "", attendeeIds: [], duration: "30", date: initialDate,
  });
  const [slots, setSlots] = useState(null);
  const [pending, setPending] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let active = true;
    getUsers()
      .then((data) => { if (active) setUsers(data); })
      .catch((err) => { if (active) setUsersError(err.message); })
      .finally(() => { if (active) setUsersLoading(false); });
    return () => { active = false; };
  }, []);

  function update(field, value) {
    setCriteria((current) => ({ ...current, [field]: value }));
    setSlots(null);
    setError("");
    setNotice("");
  }

  function toggleAttendee(id, checked) {
    update("attendeeIds", checked
      ? [...criteria.attendeeIds, id]
      : criteria.attendeeIds.filter((attendeeId) => attendeeId !== id));
  }

  async function findSlots(event) {
    event.preventDefault();
    setPending("search");
    setSlots(null);
    setError("");
    setNotice("");
    try {
      const result = await suggestSlots(Number(criteria.roomId), {
        requester_id: Number(criteria.requesterId),
        attendee_ids: criteria.attendeeIds,
        duration_minutes: Number(criteria.duration),
        date: criteria.date,
      });
      setSlots(result.slots);
    } catch (err) {
      setError(err.message);
    } finally {
      setPending(null);
    }
  }

  async function bookSlot(slot) {
    setPending(slot.start);
    setError("");
    setNotice("");
    try {
      await createBooking({
        room_id: Number(criteria.roomId),
        creator_id: Number(criteria.requesterId),
        attendee_ids: [...new Set([Number(criteria.requesterId), ...criteria.attendeeIds])],
        title: "Room booking",
        start: slot.start,
        end: slot.end,
      });
      setSlots(null);
      setNotice(`Booked for ${criteria.date} at ${formatTime(slot.start)} IST.`);
      onBooked(criteria.date);
    } catch (err) {
      if (err.status === 409) {
        setSlots(null);
        setError("That slot was just taken. Find slots again for updated availability.");
      } else {
        setError(err.message);
      }
    } finally {
      setPending(null);
    }
  }

  const loading = roomsLoading || usersLoading;
  const optionsError = roomsError ? `Could not load rooms: ${roomsError}`
    : usersError ? `Could not load users: ${usersError}` : "";
  const hasOptions = rooms.length > 0 && users.length > 0;

  return (
    <section className="card slot-finder" aria-labelledby="slot-finder-title">
      <h2 id="slot-finder-title">Find a slot</h2>
      {loading && <p role="status">Loading rooms and users…</p>}
      {optionsError && <p className="error" role="alert">{optionsError}</p>}
      {!loading && !optionsError && !hasOptions && (
        <p>At least one room and one user are needed to find a slot.</p>
      )}
      <form onSubmit={findSlots}>
        <fieldset className="slot-fields" disabled={loading || !!optionsError || !hasOptions || !!pending}>
          <label>
            Room
            <select required value={criteria.roomId} onChange={(e) => update("roomId", e.target.value)}>
              <option value="">Select a room</option>
              {rooms.map((room) => <option key={room.id} value={room.id}>{room.name}</option>)}
            </select>
          </label>
          <label>
            Book as
            <select required value={criteria.requesterId} onChange={(e) => update("requesterId", e.target.value)}>
              <option value="">Select a requester</option>
              {users.map((user) => <option key={user.id} value={user.id}>{user.name}</option>)}
            </select>
          </label>
          <label>
            Duration
            <select value={criteria.duration} onChange={(e) => update("duration", e.target.value)}>
              {DURATIONS.map((minutes) => <option key={minutes} value={minutes}>{minutes} minutes</option>)}
            </select>
          </label>
          <label>
            Date (IST)
            <input type="date" required value={criteria.date} onChange={(e) => update("date", e.target.value)} />
          </label>
          <fieldset className="slot-attendees">
            <legend>Attendees (optional)</legend>
            {users.map((user) => (
              <label key={user.id}>
                <input
                  type="checkbox"
                  checked={criteria.attendeeIds.includes(user.id)}
                  onChange={(e) => toggleAttendee(user.id, e.target.checked)}
                />
                {user.name}
              </label>
            ))}
          </fieldset>
          <button type="submit">{pending === "search" ? "Finding slots…" : "Find slots"}</button>
        </fieldset>
      </form>
      {pending && <p role="status">{pending === "search" ? "Checking availability…" : "Booking your slot…"}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {notice && <p role="status">{notice}</p>}
      {slots?.length === 0 && <p role="status">No slots available. Try a different date or duration.</p>}
      {slots?.length > 0 && (
        <ul className="suggested-slots" aria-label="Suggested slots">
          {slots.map((slot) => {
            const time = `${formatTime(slot.start)}–${formatTime(slot.end)} IST`;
            return (
              <li key={slot.start}>
                <span className="time">{time}</span>
                <button type="button" disabled={!!pending} onClick={() => bookSlot(slot)} aria-label={`Book ${time}`}>
                  {pending === slot.start ? "Booking…" : "Book"}
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
