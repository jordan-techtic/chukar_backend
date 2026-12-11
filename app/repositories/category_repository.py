"""Category persistence queries."""

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.category import Category


class CategoryRepository:
    """Data access for marketing categories."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, category_id: uuid.UUID) -> Category | None:
        """Load an active category by id."""
        category = self._db.get(Category, category_id)
        if category is None or not category.is_active:
            return None
        return category

    def list_by_ids(self, category_ids: list[uuid.UUID]) -> list[Category]:
        """Return active categories for the given ids (may be fewer than requested)."""
        if not category_ids:
            return []
        stmt = select(Category).where(
            Category.id.in_(category_ids),
            Category.is_active.is_(True),
        )
        return list(self._db.scalars(stmt).all())

    def get_by_name(
        self,
        category_name: str,
        *,
        exclude_id: uuid.UUID | None = None,
    ) -> Category | None:
        """Load an active category by unique name."""
        stmt = select(Category).where(
            Category.category_name == category_name,
            Category.is_active.is_(True),
        )
        if exclude_id is not None:
            stmt = stmt.where(Category.id != exclude_id)
        return self._db.scalars(stmt).first()

    def create(self, category: Category) -> Category:
        """Persist a new category."""
        self._db.add(category)
        self._db.commit()
        self._db.refresh(category)
        return category

    def save(self, category: Category) -> Category:
        """Commit changes to an existing category."""
        self._db.add(category)
        self._db.commit()
        self._db.refresh(category)
        return category

    def soft_delete(self, category: Category) -> None:
        """Mark a category inactive."""
        category.is_active = False
        self._db.add(category)
        self._db.commit()

    def list_active(
        self,
        *,
        search: str | None,
        offset: int,
        limit: int,
    ) -> tuple[list[Category], int]:
        """Return paginated active categories with optional search."""
        filters = [Category.is_active.is_(True)]
        if search:
            term = f"%{search.strip()}%"
            filters.append(
                or_(
                    Category.category_name.ilike(term),
                    Category.description.ilike(term),
                )
            )

        count_stmt = select(func.count()).select_from(Category).where(*filters)
        total = int(self._db.scalar(count_stmt) or 0)

        stmt = (
            select(Category)
            .where(*filters)
            .order_by(Category.category_name.asc(), Category.id.asc())
            .offset(offset)
            .limit(limit)
        )
        rows = list(self._db.scalars(stmt).all())
        return rows, total