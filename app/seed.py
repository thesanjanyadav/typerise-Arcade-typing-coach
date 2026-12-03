"""Database seeding for passages, store merch products, and CLI admin creation."""

from __future__ import annotations

import argparse
import sys

from sqlalchemy.orm import Session

from app.auth import hash_password
from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models import Passage, Product, User

DEFAULT_PASSAGES = [
    {
        "title": "Flow State Engineering",
        "category": "Tech",
        "text": (
            "Great software feels effortless because every small detail works in harmony. "
            "Clean functions, clear names, and steady focus turn complex problems into calm systems "
            "that anyone on the team can read and trust."
        ),
    },
    {
        "title": "Midnight Keyboard Rhythm",
        "category": "Focus",
        "text": (
            "Rhythm beats raw speed when building muscle memory. Keep your wrists relaxed, look ahead "
            "by two words, and let accuracy guide every keystroke until smooth cadence becomes second nature."
        ),
    },
    {
        "title": "The Art of Debugging",
        "category": "Engineering",
        "text": (
            "A stubborn bug is rarely magic; it is simply an assumption waiting to be tested. "
            "Read the stack trace carefully, reproduce the failure in isolation, and verify each step "
            "from input to output."
        ),
    },
    {
        "title": "Orbital Sunrise",
        "category": "Sci-Fi",
        "text": (
            "Every ninety minutes, astronauts aboard the station witness a thin arc of electric blue "
            "light curve across the dark horizon before golden sunlight sweeps over oceans and clouds below."
        ),
    },
    {
        "title": "Craft Over Hype",
        "category": "Design",
        "text": (
            "Timeless products respect the user's attention. Sharp contrast, generous spacing, and instant "
            "feedback make an ordinary tool feel crisp, playful, and genuinely rewarding to use every day."
        ),
    },
    {
        "title": "Latency Matters",
        "category": "Systems",
        "text": (
            "Milliseconds shape how fast an interface feels. When responses arrive in under a hundred "
            "milliseconds, the tool disappears and your mind stays locked directly on the task at hand."
        ),
    },
    {
        "title": "Mountain Trail Notes",
        "category": "Nature",
        "text": (
            "Cool pine air drifted through the valley as morning mist lifted off the granite ridge. "
            "We packed extra water, checked our compass bearings, and followed the winding switchbacks upward."
        ),
    },
]

DEFAULT_PRODUCTS = [
    {
        "name": "Water Bottle",
        "description": "Matte midnight insulated steel bottle with TypeRise laser engraving.",
        "icon": "🧴",
        "price_coins": 80,
        "stock": 15,
    },
    {
        "name": "Hoodie",
        "description": "Heavyweight 400 GSM fleece hoodie with neon cyan embroidered crest.",
        "icon": "🧥",
        "price_coins": 300,
        "stock": 8,
    },
    {
        "name": "Tote Bag",
        "description": "Durable organic canvas carryall sized for mechanical keyboards and laptops.",
        "icon": "👜",
        "price_coins": 150,
        "stock": 12,
    },
    {
        "name": "Pen",
        "description": "Precision anodized aluminum rollerball pen with smooth archival ink.",
        "icon": "🖊️",
        "price_coins": 20,
        "stock": 40,
    },
    {
        "name": "Pencil",
        "description": "Weighted mechanical drafting pencil built for clean notes and sketches.",
        "icon": "✏️",
        "price_coins": 10,
        "stock": 50,
    },
    {
        "name": "Umbrella",
        "description": "Windproof compact storm umbrella with reflective electric-cyan trim.",
        "icon": "☂️",
        "price_coins": 200,
        "stock": 10,
    },
]


def seed_initial_data(db: Session) -> None:
    """Insert default passages and merch products idempotently."""
    existing_titles = {row[0] for row in db.query(Passage.title).all()}
    for item in DEFAULT_PASSAGES:
        if item["title"] not in existing_titles:
            db.add(Passage(**item))

    existing_products = {row[0] for row in db.query(Product.name).all()}
    for item in DEFAULT_PRODUCTS:
        if item["name"] not in existing_products:
            db.add(Product(**item))

    db.commit()


def create_or_promote_admin(
    db: Session,
    email: str | None = None,
    password: str | None = None,
    name: str | None = None,
) -> User:
    """Create the admin user from .env credentials, or promote/update existing user."""
    target_email = (email or settings.admin_email).strip().lower()
    target_password = password if password is not None else settings.admin_password
    target_name = (name or settings.admin_name).strip() or "TypeRise Admin"

    if not target_email or not target_password:
        raise ValueError(
            "ADMIN_EMAIL and ADMIN_PASSWORD must be set in .env or passed via CLI flags."
        )

    user = db.query(User).filter(User.email == target_email).first()
    if user is None:
        user = User(
            name=target_name,
            email=target_email,
            password_hash=hash_password(target_password),
            coins=0,
            is_admin=True,
        )
        db.add(user)
    else:
        user.is_admin = True
        user.password_hash = hash_password(target_password)
        if name:
            user.name = target_name

    db.commit()
    db.refresh(user)
    return user


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint to initialize tables, seed defaults, and create the admin account."""
    parser = argparse.ArgumentParser(description="Seed TypeRise database and create admin user.")
    parser.add_argument("--email", help="Override ADMIN_EMAIL from .env")
    parser.add_argument("--password", help="Override ADMIN_PASSWORD from .env")
    parser.add_argument("--name", help="Override ADMIN_NAME from .env")
    parser.add_argument(
        "--skip-admin",
        action="store_true",
        help="Only seed passages and store products without creating an admin user.",
    )
    args = parser.parse_args(argv)

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_initial_data(db)
        print("Seeded default passages and store products.")
        if not args.skip_admin:
            admin = create_or_promote_admin(
                db, email=args.email, password=args.password, name=args.name
            )
            print(f"Admin account ready: {admin.email} (id={admin.id})")
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
