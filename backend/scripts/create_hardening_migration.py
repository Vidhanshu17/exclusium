from pathlib import Path
from alembic.config import Config
from alembic.script import ScriptDirectory

REV_ID = "20261204_exclusium_hardening"
VERSIONS_DIR = Path(__file__).resolve().parent.parent / "alembic" / "versions"
TARGET = VERSIONS_DIR / f"{REV_ID}.py"

cfg = Config(str(Path(__file__).resolve().parent.parent / "alembic.ini"))
script_dir = ScriptDirectory.from_config(cfg)
heads = [h for h in script_dir.get_heads() if h != REV_ID]
down_rev = repr(heads[0]) if heads else "None"

migration_body = f'''"""Exclusium production hardening: metadata, partial unique booking index, RBAC, offers, idempotency hash.

Revision ID: {REV_ID}
Revises: {heads[0] if heads else "None"}
"""
from alembic import op
import sqlalchemy as sa

revision = "{REV_ID}"
down_revision = {down_rev}
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Ensure CANCELLED exists on PostgreSQL bookingstatus enum (if column uses native enum)
    op.execute(
        """
        DO $$
        DECLARE
            enum_type_name text;
        BEGIN
            SELECT t.typname INTO enum_type_name
            FROM pg_attribute a
            JOIN pg_class c ON a.attrelid = c.oid
            JOIN pg_type t ON a.atttypid = t.oid
            WHERE c.relname = 'bookings' AND a.attname = 'status' AND t.typtype = 'e';

            IF enum_type_name IS NOT NULL THEN
                EXECUTE format('ALTER TYPE %I ADD VALUE IF NOT EXISTS %L', enum_type_name, 'CANCELLED');
            END IF;
        END $$;
        """
    )

    # 2. Ensure Exclusium tables exist for clean fresh-DB bootstrap via alembic upgrade head
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS event_metadata (
            event_id INTEGER PRIMARY KEY REFERENCES events(id) ON DELETE CASCADE,
            slug VARCHAR(160) NOT NULL DEFAULT '',
            city VARCHAR(80) NOT NULL DEFAULT 'Delhi-NCR',
            category VARCHAR(40) NOT NULL DEFAULT 'Events',
            subcategory VARCHAR(60) NOT NULL DEFAULT 'Live',
            language VARCHAR(120) NOT NULL DEFAULT 'Hindi, English',
            genre VARCHAR(120) NOT NULL DEFAULT 'Entertainment',
            format VARCHAR(80) NOT NULL DEFAULT 'Live',
            certification VARCHAR(20) NOT NULL DEFAULT 'U',
            duration VARCHAR(30) NOT NULL DEFAULT '2h 30m',
            rating DOUBLE PRECISION NOT NULL DEFAULT 9.0,
            votes_label VARCHAR(40) NOT NULL DEFAULT '12.5K+ Votes',
            is_promoted BOOLEAN NOT NULL DEFAULT FALSE,
            is_premiere BOOLEAN NOT NULL DEFAULT FALSE,
            is_coming_soon BOOLEAN NOT NULL DEFAULT FALSE,
            offer_tag VARCHAR(80),
            banner_theme VARCHAR(30) NOT NULL DEFAULT 'coral',
            cast_info VARCHAR(255),
            poster_url VARCHAR(500)
        );
        """
    )
    op.execute("ALTER TABLE event_metadata ADD COLUMN IF NOT EXISTS poster_url VARCHAR(500)")

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS offers (
            id SERIAL PRIMARY KEY,
            code VARCHAR(40) NOT NULL UNIQUE,
            title VARCHAR(120) NOT NULL,
            description VARCHAR(255) NOT NULL,
            discount_type VARCHAR(20) NOT NULL DEFAULT 'FLAT',
            discount_value NUMERIC(10, 2) NOT NULL,
            min_amount NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
            max_discount NUMERIC(10, 2),
            category_tag VARCHAR(40) NOT NULL DEFAULT 'All',
            badge_color VARCHAR(20) NOT NULL DEFAULT 'coral',
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            expires_at TIMESTAMPTZ,
            usage_limit INTEGER,
            times_used INTEGER NOT NULL DEFAULT 0,
            one_per_user BOOLEAN NOT NULL DEFAULT TRUE
        );
        """
    )
    op.execute("ALTER TABLE offers ADD COLUMN IF NOT EXISTS expires_at TIMESTAMPTZ")
    op.execute("ALTER TABLE offers ADD COLUMN IF NOT EXISTS usage_limit INTEGER")
    op.execute("ALTER TABLE offers ADD COLUMN IF NOT EXISTS times_used INTEGER NOT NULL DEFAULT 0")
    op.execute("ALTER TABLE offers ADD COLUMN IF NOT EXISTS one_per_user BOOLEAN NOT NULL DEFAULT TRUE")

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS offer_redemptions (
            id SERIAL PRIMARY KEY,
            offer_id INTEGER NOT NULL REFERENCES offers(id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            redeemed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_offer_redemption_user UNIQUE (offer_id, user_id)
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS gift_cards (
            id UUID PRIMARY KEY,
            code VARCHAR(32) NOT NULL UNIQUE,
            buyer_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            recipient_name VARCHAR(120) NOT NULL,
            recipient_email VARCHAR(255) NOT NULL,
            message VARCHAR(255),
            card_type VARCHAR(20) NOT NULL DEFAULT 'E_GIFT',
            theme VARCHAR(60) NOT NULL DEFAULT 'Entertaining Gifts',
            template_title VARCHAR(120) NOT NULL,
            initial_amount NUMERIC(10, 2) NOT NULL,
            remaining_balance NUMERIC(10, 2) NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    # 3. Security, Idempotency & Ticket Check-In columns
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS role VARCHAR(20) NOT NULL DEFAULT 'USER'")
    op.execute("ALTER TABLE bookings ADD COLUMN IF NOT EXISTS checked_in_at TIMESTAMPTZ")
    op.execute("ALTER TABLE idempotency_keys ADD COLUMN IF NOT EXISTS request_hash VARCHAR(64)")
    op.execute("ALTER TABLE idempotency_keys ADD COLUMN IF NOT EXISTS expires_at TIMESTAMPTZ")

    # 4. Replace hard UNIQUE(seat_id) on bookings with partial unique index (CONFIRMED only)
    op.execute(
        """
        DO $$
        DECLARE
            cname text;
        BEGIN
            FOR cname IN
                SELECT con.conname
                FROM pg_constraint con
                JOIN pg_class rel ON rel.oid = con.conrelid
                JOIN pg_attribute att ON att.attrelid = rel.oid AND att.attnum = ANY(con.conkey)
                WHERE rel.relname = 'bookings'
                  AND con.contype = 'u'
                  AND array_length(con.conkey, 1) = 1
                  AND att.attname = 'seat_id'
            LOOP
                EXECUTE format('ALTER TABLE bookings DROP CONSTRAINT IF EXISTS %I', cname);
            END LOOP;
        END $$;
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_bookings_confirmed_seat "
        "ON bookings (seat_id) WHERE status = 'CONFIRMED'"
    )

    # 5. Discovery & Operational Performance Indexes
    op.execute("CREATE INDEX IF NOT EXISTS ix_event_metadata_city_cat ON event_metadata (city, category)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_event_metadata_slug ON event_metadata (slug)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_idempotency_expires_at ON idempotency_keys (expires_at)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_bookings_confirmed_seat")
    op.execute("DROP INDEX IF EXISTS ix_event_metadata_city_cat")
    op.execute("DROP INDEX IF EXISTS ix_idempotency_expires_at")
    op.execute("DROP TABLE IF EXISTS offer_redemptions")
'''

TARGET.write_text(migration_body, encoding="utf-8")
print(f"[OK] Generated versioned Alembic migration: {TARGET.name} (down_revision={down_rev})")