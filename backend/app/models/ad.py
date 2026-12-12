from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class Ad(Base):
    __tablename__ = "ads"
    __table_args__ = (
        UniqueConstraint("organization_id", "source", "source_ad_id", name="uq_ad_org_source_external_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), default=1, index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(40), default="manual")
    source_ad_id: Mapped[str] = mapped_column(String(200), index=True)
    page_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    page_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    ad_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    headline: Mapped[str | None] = mapped_column(Text, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    call_to_action: Mapped[str | None] = mapped_column(String(150), nullable=True)
    media_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    media_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    meta_start_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    first_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    normalization_status: Mapped[str] = mapped_column(String(40), default="pending")
    media_fetch_status: Mapped[str] = mapped_column(String(40), default="not_attempted")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    observations: Mapped[list["AdObservation"]] = relationship(
        back_populates="ad",
        cascade="all, delete-orphan",
        order_by="AdObservation.collected_at",
    )


class AdObservation(Base):
    __tablename__ = "ad_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    ad_id: Mapped[int] = mapped_column(ForeignKey("ads.id"), index=True)
    collection_run_id: Mapped[str] = mapped_column(String(120), index=True)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    raw_record: Mapped[dict] = mapped_column(JSON)
    analysis_basis: Mapped[str] = mapped_column(String(40), default="copy_only")
    ad: Mapped[Ad] = relationship(back_populates="observations")
