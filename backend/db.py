import os
from datetime import datetime, timezone
from sqlalchemy import create_engine, String, Integer, Text, JSON, UniqueConstraint, ForeignKey
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

def now(): return datetime.now(timezone.utc).isoformat()
DATABASE_URL = os.getenv('DATABASE_URL', 'postgresql+psycopg://rating:rating_local@localhost:5432/rating')
engine = create_engine(DATABASE_URL, **({'connect_args': {'check_same_thread': False}} if DATABASE_URL.startswith('sqlite') else {}))
Session = sessionmaker(engine, expire_on_commit=False)
class Base(DeclarativeBase): pass
class User(Base):
    __tablename__='users'
    id: Mapped[str]=mapped_column(String, primary_key=True)
    password: Mapped[str]=mapped_column(Text)
    role: Mapped[str]=mapped_column(String)
    station: Mapped[str|None]=mapped_column(String, nullable=True)
class LoginSession(Base):
    __tablename__='sessions'
    id: Mapped[str]=mapped_column(String, primary_key=True)
    user_id: Mapped[str]=mapped_column(ForeignKey('users.id'))
    expires: Mapped[str]=mapped_column(String)
class Station(Base):
    __tablename__='stations'
    id: Mapped[str]=mapped_column(String, primary_key=True)
    name: Mapped[str]=mapped_column(String)
    station_class: Mapped[int]=mapped_column(Integer)
    group_id: Mapped[str]=mapped_column(String)
class Period(Base):
    __tablename__='periods'
    id: Mapped[str]=mapped_column(String, primary_key=True)
class Method(Base):
    __tablename__='methods'
    id: Mapped[str]=mapped_column(String, primary_key=True)
    data: Mapped[dict]=mapped_column(JSON)
class Indicator(Base):
    __tablename__='indicators'
    __table_args__=(UniqueConstraint('station','period','criterion','method'),)
    id: Mapped[int]=mapped_column(Integer, primary_key=True)
    station: Mapped[str]=mapped_column(ForeignKey('stations.id'))
    period: Mapped[str]=mapped_column(ForeignKey('periods.id'))
    method: Mapped[str]=mapped_column(ForeignKey('methods.id'))
    criterion: Mapped[str]=mapped_column(String)
    data: Mapped[dict]=mapped_column(JSON)
class Event(Base):
    __tablename__='events'
    id: Mapped[int]=mapped_column(Integer, primary_key=True)
    station: Mapped[str]=mapped_column(ForeignKey('stations.id'))
    period: Mapped[str]=mapped_column(ForeignKey('periods.id'))
    data: Mapped[dict]=mapped_column(JSON)
class Batch(Base):
    __tablename__='batches'
    id: Mapped[int]=mapped_column(Integer, primary_key=True)
    digest: Mapped[str]=mapped_column(String, unique=True)
    data: Mapped[dict]=mapped_column(JSON)
class Audit(Base):
    __tablename__='audit'
    id: Mapped[int]=mapped_column(Integer, primary_key=True)
    data: Mapped[dict]=mapped_column(JSON)
class Result(Base):
    __tablename__='results'
    id: Mapped[int]=mapped_column(Integer, primary_key=True)
    station: Mapped[str]=mapped_column(ForeignKey('stations.id'))
    period: Mapped[str]=mapped_column(ForeignKey('periods.id'))
    method: Mapped[str]=mapped_column(ForeignKey('methods.id'))
    data: Mapped[dict]=mapped_column(JSON)
