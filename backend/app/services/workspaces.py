from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.workspace import Workspace


def ensure_default_workspace(db: Session, organization_id: int) -> Workspace:
    workspace = db.scalar(
        select(Workspace).where(
            Workspace.organization_id == organization_id,
            Workspace.is_default.is_(True),
            Workspace.is_archived.is_(False),
        )
    )
    if workspace is None:
        workspace = Workspace(
            organization_id=organization_id,
            name="Default workspace",
            description="Organisation default workspace",
            is_default=True,
        )
        db.add(workspace)
        db.commit()
        db.refresh(workspace)
    return workspace
