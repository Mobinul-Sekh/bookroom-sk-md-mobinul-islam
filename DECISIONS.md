# Decisions and observations

- Booking intervals are half-open: a meeting ending at the next meeting's start does not overlap it. The regression test covers adjacency in both directions and an actual overlap.

## Other problems noticed

- **High:** PostgreSQL booking writes still have a race between the conflict check and insert. Add a PostgreSQL exclusion constraint before using that backend for concurrent bookings.
- **High:** Datetime validation strips timezone offsets without converting to IST. For example, `10:00+00:00` is stored as 10:00 rather than 15:30 IST, potentially causing incorrect bookings and conflicts. Seconds are also silently discarded.
- **High:** Booking creation does not enforce office hours, weekdays, 15-minute duration increments or the 15–240 minute duration limits specified in the office rules.
- **Medium:** Booking creation does not check attendee conflicts across rooms or room capacity, allowing users to be double-booked or rooms to be overfilled.
- **Medium:** The date filter only checks a booking's start date, so a booking spanning midnight is omitted from the following day's results. Such bookings are currently accepted.
- **Medium:** Booking conflict checks load every booking for the room into Python, which will become slow as history grows; filter overlapping intervals in the database.
- **Low:** The seed command drops all tables before loading sample data, so running it against a database containing real data destroys that data.

## Slot suggestion assumptions and trade-offs

- The requester is always checked for conflicts, even when absent from the attendee list. Existing booking creators also count as participants, even if not listed as attendees; duplicate attendee IDs are ignored.
- The Board Room restriction applies to the requester. An intern can attend a meeting booked by someone else. A restricted requester receives 403.
- A long meeting's room buffer blocks the next booking, and a suggested long meeting's buffer must fit before the next booking. Buffers apply only to rooms, not participants. A meeting may end at 18:30 even when its buffer extends beyond office hours.
- Weekends return an empty slot list; lunch and room/participant conflicts use half-open intervals. Existing naive database times are interpreted as IST, and suggestions include the IST offset.
- Suggestions reflect availability at search time. Booking creation still accepts requests that would fail some suggestion rules. The suggestion criteria do not specify a capacity check. Meeting extensions were left out because the API has no edit endpoint and the spec gives no extension policy.

## Concurrent bookings

- SQLite booking creation begins with `BEGIN IMMEDIATE` before reading room availability. Requests wait and recheck after the first transaction commits, then return 409 if the bookings overlap. Half-open intervals still permit adjacent bookings. We chose a database lock because separate application processes share it when they use the same SQLite file. A Python lock would protect only one process.
- SQLite permits one writer at a time across the database, so unrelated writes also wait. If the lock cannot be acquired before SQLite's busy timeout, the API returns 503 with `Retry-After`; a timeout does not establish that the room is booked. Failed requests release their transaction when the session closes.
- This protects writers using this transaction protocol against each other on the same SQLite database. Direct writes or other code paths that skip the check can still double-book. The in-memory test connection does not model separate writers, so the concurrency test uses a temporary file and separate connections.
- This guard is SQLite-specific; PostgreSQL is not protected by it. A PostgreSQL GiST exclusion constraint using `btree_gist`, room ID, and a half-open timestamp range would enforce the invariant across write paths; it needs a migration and existing overlaps must be resolved first. A room-row lock is an alternative if every writer follows the same locking protocol.

## Find a slot UI

- The starter app has no signed-in user, so the form lets the user choose a requester. The booking records that requester as the creator and an attendee, which keeps the booking consistent with the suggestion endpoint's availability check.
- Editing the search clears old suggestions. A booking conflict also clears them and prompts the user to search again. A successful booking switches the schedule to the booked date and reloads it.

## With more time

1. Normalize input timestamps to IST before storing them. Share scheduling rules between suggestions and booking creation so direct bookings also respect office hours, cleaning buffers, and participant availability.
2. Add a PostgreSQL exclusion constraint through a migration and verify the one-success, one-conflict behavior against PostgreSQL.
3. Move the booking overlap check into SQL so creating a booking does not load the room's full history.

## AI usage

- OpenAI Codex helped trace the overlap bug, implement and test the fix, build the suggestion endpoint and SQLite guard, and build and verify the React booking flow. Codex also helped document the decisions.
- Codex initially recommended a PostgreSQL exclusion constraint alongside the SQLite transaction. For this submission, we chose the SQLite guard because it covers the default local setup. The PostgreSQL constraint would require a separate schema migration and database verification.
