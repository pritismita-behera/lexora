from sqlalchemy import select
from sqlalchemy.orm import Session

from domain.models import Author, Book
from domain.schemas import BookCreate, BookUpdate


def list_books(db: Session, *, skip: int = 0, limit: int = 100, search: str | None = None):
    query = select(Book)
    if search:
        term = f"%{search.strip()}%"
        query = query.where(Book.title.ilike(term) | Book.author.ilike(term))
    return list(db.scalars(query.order_by(Book.title).offset(skip).limit(limit)))


def get_book(db: Session, book_id: int):
    return db.get(Book, book_id)


def create_book(db: Session, book: BookCreate):
    values = book.model_dump()
    if values.get("author_id"):
        author = db.get(Author, values["author_id"])
        if author is None:
            raise ValueError("Select a valid author record.")
        values["author"] = author.name
    if not values.get("author"):
        raise ValueError("Select an author record.")
    record = Book(**values)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def update_book(db: Session, record: Book, book: BookUpdate):
    changes = book.model_dump(exclude_unset=True)
    effective_total = changes.get("total_copies", record.total_copies)
    effective_available = changes.get("available_copies", record.available_copies)
    if effective_available is not None and effective_total is not None and effective_available > effective_total:
        raise ValueError("available_copies cannot exceed total_copies")
    author_id = changes.get("author_id", record.author_id)
    if author_id is not None and ("author_id" in changes or "author" in changes):
        author = db.get(Author, author_id)
        if author is None:
            raise ValueError("Select a valid author record.")
        changes["author"] = author.name
    for field, value in changes.items():
        setattr(record, field, value)
    db.commit()
    db.refresh(record)
    return record


def delete_book(db: Session, record: Book):
    db.delete(record)
    db.commit()
