import logging
import time

from sqlalchemy import create_engine
from sqlalchemy.exc import DBAPIError, OperationalError
from sqlalchemy.orm import sessionmaker, declarative_base

from app.config import settings
from app.demo_policy import is_production

_log = logging.getLogger("cropretain")

if not settings.database_url:
    if is_production(settings.app_env):
        raise RuntimeError(
            "DATABASE_URL is required when APP_ENV=production. "
            "Set it to a PostgreSQL connection string."
        )
    settings.database_url = "sqlite:///./cropretain.db"

# SQLAlchemy 2.x only understands the "postgresql://" scheme; some hosts and
# older tooling hand out "postgres://". Same database, just the accepted name.
if settings.database_url.startswith("postgres://"):
    settings.database_url = "postgresql://" + settings.database_url[len("postgres://"):]

_is_sqlite = settings.database_url.startswith("sqlite")

if _is_sqlite:
    engine = create_engine(
        settings.database_url,
        connect_args={"check_same_thread": False},
    )
else:
    # Hosted PostgreSQL (Render, Supabase) closes idle SSL connections. Earlier
    # deployments crashed with "psycopg2.OperationalError: SSL connection has
    # been closed unexpectedly". Defences, all standard SQLAlchemy/libpq knobs:
    #   * pool_pre_ping  - test a pooled connection before use; reconnect if dead
    #   * pool_recycle   - retire connections before the server/proxy idle timeout
    #   * TCP keepalives - keep idle connections from being silently dropped
    #   * connect_timeout - fail fast instead of hanging on an unreachable host
    # Pool size is kept small: managed Postgres plans cap total connections.
    engine = create_engine(
        settings.database_url,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=5,
        max_overflow=5,
        pool_timeout=30,
        connect_args={
            "connect_timeout": 10,
            "keepalives": 1,
            "keepalives_idle": 30,
            "keepalives_interval": 10,
            "keepalives_count": 5,
        },
    )
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def run_lightweight_migrations():
    """
    Additive-only migrations for existing tables -- never drops a column,
    a table, or rewrites existing row data.

    Two independent additive paths, for two different histories:

    1. SQLite-specific (PRAGMA table_info / ALTER TABLE ... ADD COLUMN),
       from before the project moved to PostgreSQL (Supabase) as its MVP
       database. Only ever applies to a pre-existing local cropwise.db
       file.
    2. Postgres-specific (ALTER TABLE ... ADD COLUMN IF NOT EXISTS, which
       SQLite doesn't support but Postgres does natively), for columns
       added to a model AFTER a Supabase database was already
       initialized -- e.g. `market_prices.source`/`source_timestamp`,
       added for multi-source (data.gov.in + Agmarknet) attribution. A
       BRAND NEW Supabase database never needs this path at all: its
       first `Base.metadata.create_all()` already includes every current
       column in one shot. This path exists only for a Supabase database
       that was seeded before a given column existed.

    Safe to run on every startup either way -- no-op once columns already
    exist, never deletes rows.
    """
    from sqlalchemy import text

    if _is_sqlite:
        with engine.connect() as conn:
            def add_column_if_missing(table: str, column: str, ddl_type: str):
                rows = conn.execute(text(f"PRAGMA table_info({table})")).fetchall()
                if not rows:
                    return  # table doesn't exist yet -- create_all will handle it
                cols = [row[1] for row in rows]
                if column not in cols:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl_type}"))
                    conn.commit()

            # Legacy columns
            add_column_if_missing("market_prices", "data_source", "VARCHAR NOT NULL DEFAULT 'demo'")
            # Phase 3/4 freshness columns
            add_column_if_missing("market_prices", "observed_at", "VARCHAR")
            add_column_if_missing("market_prices", "fetched_at", "DATETIME")
            add_column_if_missing("farmers", "last_login", "DATETIME")
            add_column_if_missing("buyers", "last_login", "DATETIME")

            # Phase 10: Transaction lifecycle columns
            add_column_if_missing("transactions", "lot_id", "INTEGER")
            add_column_if_missing("transactions", "offer_id", "INTEGER")
            add_column_if_missing("transactions", "updated_at", "DATETIME")

            # Phase 16: buyer notifications
            add_column_if_missing("notifications", "buyer_id", "INTEGER")

            # Integration pass: link transport requests to the transaction they
            # fulfil, so transport status can drive transaction status instead
            # of the transport module being an isolated island.
            add_column_if_missing("transport_requests", "transaction_id", "INTEGER")

            # Integration pass: let a buyer offer be made directly on a Lot
            # (Phase 4 sellable unit) instead of only the legacy CropListing,
            # and optionally record which BuyerDemand it fulfils -- this is
            # what actually connects Buyer Demand -> Lot -> Match -> Offer.
            add_column_if_missing("buyer_offers", "lot_id", "INTEGER")
            add_column_if_missing("buyer_offers", "buyer_demand_id", "INTEGER")

            # Transporter quote / negotiation / agreed price + delivered_at,
            # added to the TransportRequest model in this pass.
            add_column_if_missing("transport_requests", "picked_up_at", "DATETIME")
            add_column_if_missing("transport_requests", "delivered_at", "DATETIME")
            add_column_if_missing("transport_requests", "quote_status", "VARCHAR NOT NULL DEFAULT 'AWAITING_QUOTE'")
            add_column_if_missing("transport_requests", "quoted_price", "FLOAT")
            add_column_if_missing("transport_requests", "quoted_at", "DATETIME")
            add_column_if_missing("transport_requests", "counter_price", "FLOAT")
            add_column_if_missing("transport_requests", "counter_by", "VARCHAR")
            add_column_if_missing("transport_requests", "counter_at", "DATETIME")
            add_column_if_missing("transport_requests", "agreed_price", "FLOAT")
            add_column_if_missing("transport_requests", "agreed_at", "DATETIME")

            add_column_if_missing("buyer_verifications", "submitted_at", "DATETIME")
            add_column_if_missing("buyer_verifications", "reviewed_at", "DATETIME")
            add_column_if_missing("buyer_verifications", "reviewed_by", "VARCHAR")

            # Real authenticated Transporter <-> Farmer workflow. New
            # tables (transporters, transport_offers, transport_messages,
            # transport_reviews) are created by Base.metadata.create_all()
            # automatically -- only NEW COLUMNS on the pre-existing
            # transport_requests table need an explicit ADD COLUMN here.
            add_column_if_missing("transport_requests", "transporter_id", "INTEGER")
            add_column_if_missing("transport_requests", "negotiation_status", "VARCHAR NOT NULL DEFAULT 'OPEN'")
            add_column_if_missing("transport_requests", "claimed_at", "DATETIME")
            add_column_if_missing("transport_requests", "transporter_agreed_price", "FLOAT")
            add_column_if_missing("transport_requests", "transporter_agreed_at", "DATETIME")
            add_column_if_missing("transport_requests", "completed_at", "DATETIME")

            # Multi-round crop-offer negotiation. The new table
            # (buyer_offer_rounds) is created by create_all(); only new
            # COLUMNS on the pre-existing buyer_offers table need ADD COLUMN.
            add_column_if_missing("buyer_offers", "updated_at", "DATETIME")
            add_column_if_missing("buyer_offers", "accepted_round_id", "INTEGER")
            add_column_if_missing("buyer_offers", "agreed_price_per_kg", "FLOAT")
            add_column_if_missing("buyer_offers", "agreed_quantity_kg", "FLOAT")
            add_column_if_missing("buyer_offers", "agreed_at", "DATETIME")

            # Razorpay gateway linkage on payments.
            add_column_if_missing("payments", "gateway", "VARCHAR")
            add_column_if_missing("payments", "gateway_order_id", "VARCHAR")
            add_column_if_missing("payments", "gateway_payment_id", "VARCHAR")

            # Extended negotiation terms on rounds (offer_agreements is a new
            # table created by create_all()).
            add_column_if_missing("buyer_offer_rounds", "quality_grade", "VARCHAR")
            add_column_if_missing("buyer_offer_rounds", "quality_notes", "TEXT")
            add_column_if_missing("buyer_offer_rounds", "pickup_mode", "VARCHAR")
            add_column_if_missing("buyer_offer_rounds", "pickup_date", "VARCHAR")
            add_column_if_missing("buyer_offer_rounds", "delivery_location", "VARCHAR")
            add_column_if_missing("buyer_offer_rounds", "delivery_deadline", "VARCHAR")

            # Reputation / QoS evidence columns (nullable, never back-filled;
            # performance_records / reputation_disputes are new tables).
            add_column_if_missing("transport_requests", "final_charge", "FLOAT")
            add_column_if_missing("transport_requests", "final_charge_recorded_at", "DATETIME")
            add_column_if_missing("transport_requests", "cancelled_by", "VARCHAR")
            add_column_if_missing("transport_requests", "cancelled_at", "DATETIME")
            add_column_if_missing("transport_requests", "promised_delivery_by", "VARCHAR")
        return

    # Postgres path: only the columns added after the Supabase migration.
    with engine.connect() as conn:
        # Razorpay gateway linkage on payments (table itself pre-exists).
        conn.execute(text("ALTER TABLE payments ADD COLUMN IF NOT EXISTS gateway VARCHAR"))
        conn.execute(text("ALTER TABLE payments ADD COLUMN IF NOT EXISTS gateway_order_id VARCHAR"))
        conn.execute(text("ALTER TABLE payments ADD COLUMN IF NOT EXISTS gateway_payment_id VARCHAR"))
        conn.execute(text(
            "ALTER TABLE market_prices ADD COLUMN IF NOT EXISTS source VARCHAR"
        ))
        conn.execute(text(
            "ALTER TABLE market_prices ADD COLUMN IF NOT EXISTS source_timestamp VARCHAR"
        ))
        # Phase 3/4 freshness columns
        conn.execute(text(
            "ALTER TABLE market_prices ADD COLUMN IF NOT EXISTS observed_at VARCHAR"
        ))
        conn.execute(text(
            "ALTER TABLE market_prices ADD COLUMN IF NOT EXISTS fetched_at TIMESTAMP"
        ))
        # Transporter quote / negotiation / agreed price + delivered_at.
        conn.execute(text(
            "ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS picked_up_at TIMESTAMP"
        ))
        conn.execute(text(
            "ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS delivered_at TIMESTAMP"
        ))
        conn.execute(text(
            "ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS quote_status VARCHAR NOT NULL DEFAULT 'AWAITING_QUOTE'"
        ))
        conn.execute(text(
            "ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS quoted_price DOUBLE PRECISION"
        ))
        conn.execute(text(
            "ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS quoted_at TIMESTAMP"
        ))
        conn.execute(text(
            "ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS counter_price DOUBLE PRECISION"
        ))
        conn.execute(text(
            "ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS counter_by VARCHAR"
        ))
        conn.execute(text(
            "ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS counter_at TIMESTAMP"
        ))
        conn.execute(text(
            "ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS agreed_price DOUBLE PRECISION"
        ))
        conn.execute(text(
            "ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS agreed_at TIMESTAMP"
        ))
        conn.execute(text(
            "ALTER TABLE buyer_verifications ADD COLUMN IF NOT EXISTS submitted_at TIMESTAMP"
        ))
        conn.execute(text(
            "ALTER TABLE buyer_verifications ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMP"
        ))
        conn.execute(text(
            "ALTER TABLE buyer_verifications ADD COLUMN IF NOT EXISTS reviewed_by VARCHAR"
        ))
        # Real authenticated Transporter <-> Farmer workflow. New tables
        # (transporters, transport_offers, transport_messages,
        # transport_reviews) are created by Base.metadata.create_all()
        # automatically on a fresh or already-migrated Supabase database --
        # only the new columns on the pre-existing transport_requests
        # table need an explicit ADD COLUMN IF NOT EXISTS here.
        conn.execute(text(
            "ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS transporter_id INTEGER"
        ))
        conn.execute(text(
            "ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS negotiation_status VARCHAR NOT NULL DEFAULT 'OPEN'"
        ))
        conn.execute(text(
            "ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS claimed_at TIMESTAMP"
        ))
        conn.execute(text(
            "ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS transporter_agreed_price DOUBLE PRECISION"
        ))
        conn.execute(text(
            "ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS transporter_agreed_at TIMESTAMP"
        ))
        conn.execute(text(
            "ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS completed_at TIMESTAMP"
        ))
        # Multi-round crop-offer negotiation columns (table is created by create_all).
        conn.execute(text("ALTER TABLE buyer_offers ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP"))
        conn.execute(text("ALTER TABLE buyer_offers ADD COLUMN IF NOT EXISTS accepted_round_id INTEGER"))
        conn.execute(text("ALTER TABLE buyer_offers ADD COLUMN IF NOT EXISTS agreed_price_per_kg DOUBLE PRECISION"))
        conn.execute(text("ALTER TABLE buyer_offers ADD COLUMN IF NOT EXISTS agreed_quantity_kg DOUBLE PRECISION"))
        conn.execute(text("ALTER TABLE buyer_offers ADD COLUMN IF NOT EXISTS agreed_at TIMESTAMP"))
        # Extended negotiation terms on rounds (offer_agreements is created by create_all).
        for col, ddl in (("quality_grade", "VARCHAR"), ("quality_notes", "TEXT"), ("pickup_mode", "VARCHAR"),
                         ("pickup_date", "VARCHAR"), ("delivery_location", "VARCHAR"),
                         ("delivery_deadline", "VARCHAR")):
            conn.execute(text(f"ALTER TABLE buyer_offer_rounds ADD COLUMN IF NOT EXISTS {col} {ddl}"))
        # Reputation / QoS evidence columns (nullable, never back-filled).
        conn.execute(text("ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS final_charge DOUBLE PRECISION"))
        conn.execute(text("ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS final_charge_recorded_at TIMESTAMP"))
        conn.execute(text("ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS cancelled_by VARCHAR"))
        conn.execute(text("ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS cancelled_at TIMESTAMP"))
        conn.execute(text("ALTER TABLE transport_requests ADD COLUMN IF NOT EXISTS promised_delivery_by VARCHAR"))
        conn.commit()


# Bounded retry for transient connection failures during startup only. Hosted
# Postgres can refuse or drop the very first connections while it wakes up or
# a deploy overlaps. Three attempts with 1s/2s backoff, then the real error is
# raised -- failures are never swallowed and never retried forever. SQLite
# (local files) is never retried: a failure there is a real problem.
INIT_MAX_ATTEMPTS = 3
INIT_BACKOFF_SECONDS = 1.0


def init_database(max_attempts: int = INIT_MAX_ATTEMPTS, sleep=time.sleep) -> None:
    """The single, explicit way to create/upgrade the schema.

    Nothing in this module or in app.main does this at import time; callers
    (FastAPI startup, `python -m app.init_db`) invoke it deliberately.

    * Imports app.models first so EVERY table is registered on Base.metadata
      before create_all(); otherwise create_all() silently creates nothing.
    * create_all() only adds missing tables; run_lightweight_migrations() only
      adds missing columns. Neither drops, truncates or rewrites data, so it
      is safe on an existing production database and safe to repeat.
    """
    from app import models  # noqa: F401  (registers all tables on Base.metadata)

    attempts = 1 if _is_sqlite else max(1, max_attempts)
    for attempt in range(1, attempts + 1):
        try:
            Base.metadata.create_all(bind=engine)
            run_lightweight_migrations()
            return
        except (OperationalError, DBAPIError) as exc:
            transient = isinstance(exc, OperationalError) or getattr(exc, "connection_invalidated", False)
            if attempt >= attempts or not transient:
                _log.error("database init failed (attempt %d/%d): %s", attempt, attempts, type(exc).__name__)
                raise
            delay = INIT_BACKOFF_SECONDS * (2 ** (attempt - 1))
            _log.warning(
                "database init attempt %d/%d failed (%s); retrying in %.1fs",
                attempt, attempts, type(exc).__name__, delay,
            )
            engine.dispose()  # drop pooled connections that may be dead
            sleep(delay)
