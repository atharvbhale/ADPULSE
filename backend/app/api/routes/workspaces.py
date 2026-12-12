from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.auth import AuthContext, get_current_context, require_writer
from app.models.ad import Ad
from app.models.workspace import Workspace
from app.schemas.workspace import WorkspaceCreate, WorkspaceRead, WorkspaceUpdate
from app.services.workspaces import ensure_default_workspace

router = APIRouter(prefix="/workspaces", tags=["workspaces"])



def as_read(workspace: Workspace, ad_count: int) -> WorkspaceRead:
    return WorkspaceRead.model_validate({
        "id": workspace.id,
        "name": workspace.name,
        "description": workspace.description,
        "is_default": workspace.is_default,
        "is_archived": workspace.is_archived,
        "created_at": workspace.created_at,
        "ad_count": ad_count,
    })


@router.get("", response_model=list[WorkspaceRead])
def list_workspaces(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    ensure_default_workspace(db, context.organization_id)
    rows = db.execute(
        select(Workspace, func.count(Ad.id))
        .outerjoin(Ad, Ad.workspace_id == Workspace.id)
        .where(Workspace.is_archived.is_(False), Workspace.organization_id == context.organization_id)
        .group_by(Workspace.id)
        .order_by(Workspace.is_default.desc(), Workspace.created_at.asc())
    ).all()
    return [as_read(workspace, count) for workspace, count in rows]


@router.post("", response_model=WorkspaceRead, status_code=201)
def create_workspace(payload: WorkspaceCreate, context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    require_writer(context)
    workspace = Workspace(organization_id=context.organization_id, name=payload.name.strip(), description=payload.description)
    if not workspace.name:
        raise HTTPException(422, "Workspace name cannot be blank")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return as_read(workspace, 0)


@router.patch("/{workspace_id}", response_model=WorkspaceRead)
def update_workspace(workspace_id: int, payload: WorkspaceUpdate, context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    require_writer(context)
    workspace = db.scalar(select(Workspace).where(Workspace.id == workspace_id, Workspace.organization_id == context.organization_id))
    if not workspace or workspace.is_archived:
        raise HTTPException(404, "Workspace not found")
    values = payload.model_dump(exclude_unset=True)
    for key, value in values.items():
        if key == "name":
            if value is None:
                raise HTTPException(422, "Workspace name cannot be null")
            value = value.strip()
            if not value:
                raise HTTPException(422, "Workspace name cannot be blank")
        setattr(workspace, key, value)
    db.commit()
    db.refresh(workspace)
    count = db.scalar(select(func.count(Ad.id)).where(Ad.workspace_id == workspace.id)) or 0
    return as_read(workspace, count)


@router.delete("/{workspace_id}", status_code=204)
def archive_workspace(workspace_id: int, context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    if context.role not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Only organisation owners and admins can archive workspaces")
    workspace = db.scalar(select(Workspace).where(Workspace.id == workspace_id, Workspace.organization_id == context.organization_id))
    if not workspace or workspace.is_archived:
        raise HTTPException(404, "Workspace not found")
    if workspace.is_default:
        raise HTTPException(409, "The default workspace cannot be archived")
    destination = db.scalar(
        select(Workspace).where(
            Workspace.organization_id == context.organization_id,
            Workspace.is_default.is_(True),
            Workspace.is_archived.is_(False),
        )
    )
    if destination is None:
        raise HTTPException(409, "No active default workspace is available")
    db.query(Ad).filter(Ad.workspace_id == workspace.id).update(
        {Ad.workspace_id: destination.id}, synchronize_session=False
    )
    workspace.is_archived = True
    db.commit()
