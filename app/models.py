import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, Float, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class VideoStatus(str, enum.Enum):
    processing = "processing"
    ready = "ready"
    failed = "failed"


class User(Base):
    __tablename__ = "User"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    email: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column("passwordHash", String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        "createdAt", DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    videos: Mapped[list["Video"]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    watch_history: Mapped[list["WatchProgress"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Video(Base):
    __tablename__ = "Video"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    owner_id: Mapped[str] = mapped_column("ownerId", ForeignKey("User.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(String, default="", nullable=False)
    category: Mapped[str] = mapped_column(String, default="Uploads", nullable=False)
    status: Mapped[VideoStatus] = mapped_column(
        Enum(
            VideoStatus,
            name="VideoStatus",
            native_enum=True,
            values_callable=lambda items: [item.value for item in items],
            create_constraint=False,
        ),
        default=VideoStatus.processing,
        nullable=False,
    )
    duration: Mapped[float | None] = mapped_column(Float, nullable=True)
    thumbnail_path: Mapped[str | None] = mapped_column("thumbnailPath", String, nullable=True)
    hls_path: Mapped[str | None] = mapped_column("hlsPath", String, nullable=True)
    original_path: Mapped[str] = mapped_column("originalPath", String, nullable=False)
    error_message: Mapped[str | None] = mapped_column("errorMessage", Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        "createdAt", DateTime(timezone=True), server_default=func.now(), default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        "updatedAt",
        DateTime(timezone=True),
        server_default=func.now(),
        default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    owner: Mapped[User] = relationship(back_populates="videos")
    watch_history: Mapped[list["WatchProgress"]] = relationship(
        back_populates="video", cascade="all, delete-orphan"
    )


class WatchProgress(Base):
    __tablename__ = "WatchProgress"
    __table_args__ = (UniqueConstraint("userId", "videoId", name="WatchProgress_userId_videoId_key"),)

    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column("userId", ForeignKey("User.id", ondelete="CASCADE"), nullable=False)
    video_id: Mapped[str] = mapped_column("videoId", ForeignKey("Video.id", ondelete="CASCADE"), nullable=False)
    position_seconds: Mapped[float] = mapped_column("positionSeconds", Float, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        "updatedAt",
        DateTime(timezone=True),
        server_default=func.now(),
        default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    user: Mapped[User] = relationship(back_populates="watch_history")
    video: Mapped[Video] = relationship(back_populates="watch_history")
