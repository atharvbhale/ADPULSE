from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ad import Ad
from app.models.workspace import Workspace


def get_accessible_ad(db: Session, ad_id: int, organization_id: int) -> Ad:
    ad = db.scalar(
        select(Ad)
        .join(Workspace, Workspace.id == Ad.workspace_id)
        .where(Ad.id == ad_id, Workspace.organization_id == organization_id)
    )
    if ad is None:
        # Do not disclose whether an inaccessible object exists.
        raise HTTPException(status_code=404, detail="Ad not found")
    return ad
