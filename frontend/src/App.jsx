import { useEffect, useState } from "react";
import { getRooms } from "./api.js";
import DateNav from "./components/DateNav.jsx";
import RoomList from "./components/RoomList.jsx";
import BookingList from "./components/BookingList.jsx";
import SlotFinder from "./components/SlotFinder.jsx";

const FIRST_SEEDED_DAY = "2026-12-07";

export default function App() {
  const [date, setDate] = useState(FIRST_SEEDED_DAY);
  const [rooms, setRooms] = useState([]);
  const [roomsLoading, setRoomsLoading] = useState(true);
  const [roomsError, setRoomsError] = useState("");
  const [bookingRevision, setBookingRevision] = useState(0);

  useEffect(() => {
    let active = true;
    getRooms()
      .then((data) => { if (active) setRooms(data); })
      .catch((err) => { if (active) setRoomsError(err.message); })
      .finally(() => { if (active) setRoomsLoading(false); });
    return () => { active = false; };
  }, []);

  function showBooking(bookingDate) {
    setDate(bookingDate);
    setBookingRevision((revision) => revision + 1);
  }

  return (
    <main>
      <header>
        <h1>RoomBook</h1>
        <DateNav date={date} onChange={setDate} />
      </header>
      <div className="layout">
        <RoomList rooms={rooms} loading={roomsLoading} error={roomsError} />
        <BookingList key={`${date}:${bookingRevision}`} date={date} />
      </div>
      <SlotFinder
        initialDate={FIRST_SEEDED_DAY}
        rooms={rooms}
        roomsLoading={roomsLoading}
        roomsError={roomsError}
        onBooked={showBooking}
      />
    </main>
  );
}
