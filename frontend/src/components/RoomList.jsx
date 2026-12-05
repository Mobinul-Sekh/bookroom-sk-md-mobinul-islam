export default function RoomList({ rooms, loading, error }) {
  return (
    <section className="card">
      <h2>Rooms</h2>
      {loading && <p className="muted">Loading…</p>}
      {error && <p className="error">{error}</p>}
      <ul>
        {rooms.map((room) => (
          <li key={room.id}>
            <strong>{room.name}</strong>
            <span className="muted"> · seats {room.capacity}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
