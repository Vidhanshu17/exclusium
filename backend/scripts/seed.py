import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select

from app.core.database import AsyncSessionLocal
from app.models import Event, Seat, SeatStatus

ROWS = ["A", "B", "C", "D", "E", "F"]
SEATS_PER_ROW = 10

ROW_PRICING = {
    "A": Decimal("2500.00"),
    "B": Decimal("2500.00"),
    "C": Decimal("1500.00"),
    "D": Decimal("1500.00"),
    "E": Decimal("800.00"),
    "F": Decimal("800.00"),
}

SAMPLE_EVENTS = [
    {
        "title": "Coldplay: Music of the Spheres Live",
        "description": "Stadium night tour featuring full light-band experience.",
        "venue": "DY Patil Stadium, Mumbai",
        "days_from_now": 14,
    },
    {
        "title": "India vs Australia — T20 Night Finale",
        "description": "Championship decider under floodlights.",
        "venue": "Narendra Modi Stadium, Ahmedabad",
        "days_from_now": 21,
    },
    {
        "title": "Interstellar 10th Anniversary — IMAX 70mm",
        "description": "Special restored 70mm projection screening.",
        "venue": "PVR ICON IMAX, Bengaluru",
        "days_from_now": 7,
    },
]


async def seed() -> None:
    async with AsyncSessionLocal() as db:
        existing_count = await db.scalar(select(func.count(Event.id)))
        if existing_count and existing_count > 0:
            print(f"Database already seeded with {existing_count} events. Skipping.")
            return

        now = datetime.now(timezone.utc)
        total_seats = len(ROWS) * SEATS_PER_ROW

        for item in SAMPLE_EVENTS:
            event = Event(
                title=item["title"],
                description=item["description"],
                venue=item["venue"],
                start_time=now + timedelta(days=item["days_from_now"]),
                total_seats=total_seats,
            )
            db.add(event)
            await db.flush()

            seats = [
                Seat(
                    event_id=event.id,
                    row_label=row,
                    seat_number=num,
                    price=ROW_PRICING[row],
                    status=SeatStatus.AVAILABLE,
                )
                for row in ROWS
                for num in range(1, SEATS_PER_ROW + 1)
            ]
            db.add_all(seats)

        await db.commit()
        print(f"Seeded {len(SAMPLE_EVENTS)} events ({total_seats} seats each).")


if __name__ == "__main__":
    asyncio.run(seed())