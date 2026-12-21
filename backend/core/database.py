import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker


load_dotenv()


class Base(DeclarativeBase):
    pass


DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "mysql+pymysql://root:password@localhost:3306/lexora",
)
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


AUDIT_COLUMNS = {
    "created_by": "INTEGER NULL",
    "updated_by": "INTEGER NULL",
    "created_date": "DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP",
    "updated_date": "DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP",
}


def ensure_audit_columns() -> None:
    """Add audit columns to existing installations without destroying data.

    ``create_all`` only creates missing tables; it does not alter tables that
    already exist. This small, idempotent upgrade keeps existing MySQL
    installations compatible while a proper migration tool is introduced.
    """
    inspector = inspect(engine)
    if engine.dialect.name == "sqlite":
        # SQLite test databases are usually recreated from metadata, but keep
        # persisted development databases compatible with the issue upgrade.
        if inspector.has_table("book_issues"):
            existing = {column["name"] for column in inspector.get_columns("book_issues")}
            with engine.begin() as connection:
                if "returned_at" not in existing:
                    connection.execute(text("ALTER TABLE `book_issues` ADD COLUMN `returned_at` DATETIME NULL"))
                    if "return_date" in existing:
                        connection.execute(text("UPDATE `book_issues` SET `returned_at` = `return_date` WHERE `return_date` IS NOT NULL"))
                if "fine_amount" not in existing:
                    connection.execute(text("ALTER TABLE `book_issues` ADD COLUMN `fine_amount` NUMERIC(10, 2) NOT NULL DEFAULT 0"))
                if "status" in existing:
                    connection.execute(text("UPDATE `book_issues` SET `status` = 'active' WHERE `status` = 'issued'"))
        return
    for table in ("books", "authors", "publishers", "categories", "users", "admins", "book_issues", "notices"):
        if not inspector.has_table(table):
            continue
        existing = {column["name"] for column in inspector.get_columns(table)}
        for column, definition in AUDIT_COLUMNS.items():
            if column not in existing:
                with engine.begin() as connection:
                    connection.execute(text(f"ALTER TABLE `{table}` ADD COLUMN `{column}` {definition}"))

    if inspector.has_table("book_issues"):
        existing = {column["name"] for column in inspect(engine).get_columns("book_issues")}
        with engine.begin() as connection:
            if "returned_at" not in existing:
                connection.execute(text("ALTER TABLE `book_issues` ADD COLUMN `returned_at` DATETIME NULL"))
                if "return_date" in existing:
                    connection.execute(text("UPDATE `book_issues` SET `returned_at` = TIMESTAMP(`return_date`) WHERE `return_date` IS NOT NULL"))
            if "fine_amount" not in existing:
                connection.execute(text("ALTER TABLE `book_issues` ADD COLUMN `fine_amount` NUMERIC(10, 2) NOT NULL DEFAULT 0"))
            connection.execute(text("UPDATE `book_issues` SET `status` = 'active' WHERE `status` = 'issued'"))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
