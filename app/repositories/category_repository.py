"""Category persistence layer."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.category import Category


class CategoryRepository:
    """Database access for marketing categories."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, category: Category) -> Category:
        """Persist a new category."""
        self._db.add(category)
        self._db.commit()
        self._db.refresh(category)
        return category

    def exists_by_name(self, category_name: str) -> bool:
        """Return True if a category with the given name already exists."""
        statement = select(Category.id).where(Category.category_name == category_name)
        return self._db.scalar(statement) is not None