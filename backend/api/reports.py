import csv
import io
from datetime import date

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from api.auth import require_admin
from core.database import get_db
from domain.models import Book, BookIssue, Category

router = APIRouter(prefix="/reports", tags=["reports"], dependencies=[Depends(require_admin)])


@router.get("/summary")
def summary(db: Session = Depends(get_db)):
    today = date.today()
    for issue in db.query(BookIssue).filter(BookIssue.status == "active", BookIssue.due_date < today).all():
        issue.status = "overdue"
    db.commit()
    top = db.query(Book.title, func.count(BookIssue.issue_id).label("borrow_count")).join(BookIssue, BookIssue.book_id == Book.id).group_by(Book.id, Book.title).order_by(func.count(BookIssue.issue_id).desc()).limit(5).all()
    counts = dict(db.query(BookIssue.status, func.count(BookIssue.issue_id)).group_by(BookIssue.status).all())
    categories = db.query(Category.category_name, func.count(Book.id)).outerjoin(Book, Book.category_id == Category.category_id).group_by(Category.category_id, Category.category_name).all()
    return {"top_books": [{"title": title, "borrow_count": count} for title, count in top], "active_count": counts.get("active", 0), "overdue_count": counts.get("overdue", 0), "books_by_category": [{"category": name, "book_count": count} for name, count in categories]}


def csv_response(filename, headers, rows):
    buffer = io.StringIO(); writer = csv.writer(buffer); writer.writerow(headers); writer.writerows(rows)
    return StreamingResponse(iter(["\ufeff" + buffer.getvalue()]), media_type="text/csv", headers={"Content-Disposition": f"attachment; filename={filename}"})


@router.get("/inventory.csv")
def inventory(db: Session = Depends(get_db)):
    books = db.query(Book).order_by(Book.title).all()
    return csv_response("inventory.csv", ["Book ID", "Title", "Author", "ISBN", "Category", "Total Copies", "Available Copies", "Status", "Location"], [[b.id,b.title,b.author,b.isbn,b.category,b.total_copies,b.available_copies,b.status,b.location] for b in books])


@router.get("/borrowing-history.csv")
def history(db: Session = Depends(get_db)):
    issues = db.query(BookIssue).order_by(BookIssue.issue_date.desc()).all()
    return csv_response("borrowing-history.csv", ["Issue ID", "User ID", "Book ID", "Issue Date", "Due Date", "Returned At", "Status", "Fine Amount"], [[i.issue_id,i.user_id,i.book_id,i.issue_date,i.due_date,i.returned_at,i.status,i.fine_amount] for i in issues])


@router.get("/overdue-books.csv")
def overdue(db: Session = Depends(get_db)):
    issues = db.query(BookIssue).filter((BookIssue.status == "overdue") | ((BookIssue.status == "active") & (BookIssue.due_date < date.today()))).all()
    return csv_response("overdue-books.csv", ["Issue ID", "User ID", "Book ID", "Due Date", "Days Overdue"], [[i.issue_id,i.user_id,i.book_id,i.due_date,(date.today()-i.due_date).days] for i in issues])
