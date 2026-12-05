const BASE = "/api";

async function request(path, options) {
  const res = await fetch(BASE + path, options);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const detail = typeof body.detail === "string" ? body.detail : null;
    const error = new Error(detail || `Request failed (${res.status})`);
    error.status = res.status;
    throw error;
  }
  return res.json();
}

export const getRooms = () => request("/rooms");

export const getUsers = () => request("/users");

export const getBookings = (date) => request(`/bookings?date=${date}`);

const post = (path, body) =>
  request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

export const suggestSlots = (roomId, criteria) => post(`/rooms/${roomId}/suggest`, criteria);

export const createBooking = (booking) => post("/bookings", booking);
