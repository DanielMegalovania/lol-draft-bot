from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Player(Base):
    __tablename__ = "players"

    puuid: Mapped[str] = mapped_column(String(100), primary_key=True)
    game_name: Mapped[str] = mapped_column(String(64), index=True)
    tag_line: Mapped[str] = mapped_column(String(16), index=True)
    summoner_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    summoner_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    platform: Mapped[str] = mapped_column(String(8), index=True)
    region: Mapped[str] = mapped_column(String(16), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    participants: Mapped[list[Participant]] = relationship(back_populates="player")


class Match(Base):
    __tablename__ = "matches"

    match_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    platform: Mapped[str] = mapped_column(String(8), index=True)
    queue_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    game_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    game_creation: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    game_duration: Mapped[int | None] = mapped_column(Integer, nullable=True)
    winning_team_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    participants: Mapped[list[Participant]] = relationship(back_populates="match")


class Participant(Base):
    __tablename__ = "participants"
    __table_args__ = (
        UniqueConstraint("match_id", "puuid", name="uq_match_player"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[str] = mapped_column(ForeignKey("matches.match_id", ondelete="CASCADE"), index=True)
    puuid: Mapped[str] = mapped_column(ForeignKey("players.puuid", ondelete="CASCADE"), index=True)
    champion_name: Mapped[str] = mapped_column(String(64), index=True)
    champion_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    team_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    win: Mapped[bool] = mapped_column(Boolean, index=True)
    kills: Mapped[int] = mapped_column(Integer, default=0)
    deaths: Mapped[int] = mapped_column(Integer, default=0)
    assists: Mapped[int] = mapped_column(Integer, default=0)
    total_minions_killed: Mapped[int] = mapped_column(Integer, default=0)
    neutral_minions_killed: Mapped[int] = mapped_column(Integer, default=0)
    gold_earned: Mapped[int] = mapped_column(Integer, default=0)
    total_damage_dealt_to_champions: Mapped[int] = mapped_column(Integer, default=0)
    vision_score: Mapped[int] = mapped_column(Integer, default=0)
    turret_kills: Mapped[int] = mapped_column(Integer, default=0)
    dragon_kills: Mapped[int] = mapped_column(Integer, default=0)
    baron_kills: Mapped[int] = mapped_column(Integer, default=0)
    damage_per_minute: Mapped[float | None] = mapped_column(Float, nullable=True)
    kill_participation: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    match: Mapped[Match] = relationship(back_populates="participants")
    player: Mapped[Player] = relationship(back_populates="participants")
