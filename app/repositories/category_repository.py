"""Category persistence queries."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.category import Category


class CategoryRepository:
    """Data access for marketing categories."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_name(self, category_name: str) -> Category | None:
        """Load an active category by unique name."""
        stmt = select(Category).where(
            Category.category_name == category_name,
            Category.is_active.is_(True),
        )
        return self._db.scalars(stmt).first()

    def create(self, category: Category) -> Category:
        """Persist a new category."""
        self._db.add(category)
        self._db.commit()
        self._db.refresh(category)
        return category