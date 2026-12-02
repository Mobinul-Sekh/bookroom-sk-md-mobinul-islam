# Decisions and observations

- Booking intervals are half-open: a meeting ending at the next meeting's start does not overlap it. The regression test covers adjacency in both directions and an actual overlap.

## Other problems noticed

- **High:** The conflict check and insert are separate operations, so concurrent requests can both pass the check and double-book a room. A database-level constraint or appropriately scoped transaction/lock is needed.
- **High:** Datetime validation strips timezone offsets without converting to IST. For example, `10:00+00:00` is stored as 10:00 rather than 15:30 IST, potentially causing incorrect bookings and conflicts. Seconds are also silently discarded.
- **High:** Booking creation does not enforce office hours, weekdays, 15-minute duration increments or the 15–240 minute duration limits specified in the office rules.
- **Medium:** Booking creation does not check attendee conflicts across rooms or room capacity, allowing users to be double-booked or rooms to be overfilled.
- **Medium:** The date filter only checks a booking's start date, so a booking spanning midnight is omitted from the following day's results. Such bookings are currently accepted.
- **Medium:** Booking conflict checks load every booking for the room into Python, which will become slow as history grows; filter overlapping intervals in the database.
- **Low:** The seed command drops all tables before loading sample data, so running it against a database containing real data destroys that data.

## AI usage

- OpenAI Codex was used to inspect the code, implement the interval fix, write the regression test.
