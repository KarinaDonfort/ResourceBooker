import sqlite3
import statistics
import time
from datetime import UTC, datetime, timedelta

ROW_COUNT = 100_000
RUNS = 9
QUERY = """
SELECT id, resource_id, status, start_at
FROM bookings
WHERE resource_id = ? AND status = ?
ORDER BY start_at, id
LIMIT 50
"""
INDEX_NAME = "ix_bookings_resource_status_start_at"


def plan(connection: sqlite3.Connection) -> list[str]:
    return [
        row[3]
        for row in connection.execute(
            "EXPLAIN QUERY PLAN " + QUERY,
            (17, "confirmed"),
        )
    ]


def median_query_ms(connection: sqlite3.Connection) -> float:
    measurements = []
    for _ in range(RUNS):
        started = time.perf_counter()
        connection.execute(QUERY, (17, "confirmed")).fetchall()
        measurements.append((time.perf_counter() - started) * 1000)
    return statistics.median(measurements)


def main() -> None:
    connection = sqlite3.connect(":memory:")
    connection.execute(
        """
        CREATE TABLE bookings (
            id INTEGER PRIMARY KEY,
            resource_id INTEGER NOT NULL,
            status TEXT NOT NULL,
            start_at TEXT NOT NULL
        )
        """
    )
    first_start = datetime(2026, 1, 1, tzinfo=UTC)
    connection.executemany(
        "INSERT INTO bookings(resource_id, status, start_at) VALUES (?, ?, ?)",
        (
            (
                number % 200 + 1,
                ("pending", "confirmed", "cancelled", "completed")[number % 4],
                (first_start + timedelta(minutes=number)).isoformat(),
            )
            for number in range(ROW_COUNT)
        ),
    )
    connection.commit()

    before_result = connection.execute(QUERY, (17, "confirmed")).fetchall()
    before_plan = plan(connection)
    before_ms = median_query_ms(connection)

    connection.execute(
        f"CREATE INDEX {INDEX_NAME} ON bookings(resource_id, status, start_at, id)"
    )
    connection.execute("ANALYZE")
    after_result = connection.execute(QUERY, (17, "confirmed")).fetchall()
    after_plan = plan(connection)
    after_ms = median_query_ms(connection)

    if before_result != after_result:
        raise RuntimeError("The index changed the query result")
    if not any(INDEX_NAME in detail for detail in after_plan):
        raise RuntimeError("SQLite did not use the composite index")

    print(f"Rows: {ROW_COUNT:,}; median of {RUNS} query runs")
    print(f"Before index: {before_ms:.3f} ms")
    for detail in before_plan:
        print(f"  plan: {detail}")
    print(f"After index:  {after_ms:.3f} ms")
    for detail in after_plan:
        print(f"  plan: {detail}")
    if before_ms:
        print(f"Measured speed-up: {before_ms / after_ms:.2f}x")
    connection.close()


if __name__ == "__main__":
    main()
