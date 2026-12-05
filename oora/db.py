"""Structured data repository (SQLAlchemy ORM; SQLite by default, PostgreSQL-ready).

Design points
-------------
* ONE table of data points for original, derived and model-generated values, told apart by
  `origin`. Derived values therefore become inputs for further analysis with no extra code.
* `variables` and `categories` are rows, not columns, so new categories and indicators can be
  added while the system runs.
* `geographies` is a self-referencing hierarchy (district > tehsil > block > facility/station),
  with coordinates where available.
* `lineage` is an explicit edge table (child <- parent). It feeds lineage queries, cycle checks
  and the methodology documents.
* `raw_records` keeps the original extracted text of every cell or sentence, untouched.
"""
from __future__ import annotations

import datetime as dt

from sqlalchemy import (JSON, Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint,
                        create_engine, Index)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

from config.settings import DB_URL

Base = declarative_base()


def now():
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"
    id = Column(Integer, primary_key=True)
    started = Column(DateTime, default=now)
    finished = Column(DateTime)
    status = Column(String(20), default="running")
    steps = Column(JSON, default=list)
    config = Column(JSON, default=dict)


class Document(Base):
    __tablename__ = "documents"
    id = Column(Integer, primary_key=True)
    filename = Column(String(300), nullable=False)
    sha256 = Column(String(64), unique=True, nullable=False)
    title = Column(String(500))
    n_pages = Column(Integer)
    ingested_at = Column(DateTime, default=now)
    pages = relationship("Page", back_populates="document", cascade="all, delete-orphan")


class Page(Base):
    __tablename__ = "pages"
    id = Column(Integer, primary_key=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False)
    page_no = Column(Integer, nullable=False)
    text = Column(Text)
    method = Column(String(10))
    n_tables = Column(Integer, default=0)
    document = relationship("Document", back_populates="pages")


class RawRecord(Base):
    """Original extracted information, preserved verbatim (never modified after insert)."""
    __tablename__ = "raw_records"
    id = Column(Integer, primary_key=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False)
    page_no = Column(Integer)
    kind = Column(String(20))
    table_ref = Column(String(200))
    row_label = Column(String(300))
    column_header = Column(String(300))
    raw_text = Column(Text)
    context = Column(Text)
    created = Column(DateTime, default=now)


class Category(Base):
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True)
    name = Column(String(120), nullable=False)
    parent_id = Column(Integer, ForeignKey("categories.id"))
    __table_args__ = (UniqueConstraint("name", "parent_id"),)


class Variable(Base):
    __tablename__ = "variables"
    id = Column(Integer, primary_key=True)
    key = Column(String(200), unique=True, nullable=False)
    label = Column(String(300))
    category = Column(String(120))
    subcategory = Column(String(120))
    unit = Column(String(60))
    unit_kind = Column(String(40))
    entity = Column(String(80))
    polarity = Column(Integer, default=0)
    origin = Column(String(10), default="original")
    rule = Column(String(60))
    description = Column(Text)
    classified_by = Column(String(20))
    classification = Column(JSON)
    created = Column(DateTime, default=now)


class Geography(Base):
    __tablename__ = "geographies"
    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    level = Column(String(30), nullable=False)
    parent_id = Column(Integer, ForeignKey("geographies.id"))
    lat = Column(Float)
    lon = Column(Float)
    attrs = Column(JSON, default=dict)
    __table_args__ = (UniqueConstraint("name", "level"),)


class DataPoint(Base):
    __tablename__ = "data_points"
    id = Column(String(20), primary_key=True)
    variable_id = Column(Integer, ForeignKey("variables.id"), nullable=False)
    value = Column(Float)
    value_text = Column(String(200))
    unit = Column(String(60))
    geography_id = Column(Integer, ForeignKey("geographies.id"))
    period = Column(String(20))
    period_start = Column(DateTime)
    period_end = Column(DateTime)
    period_type = Column(String(15))
    origin = Column(String(10), nullable=False)
    basis = Column(String(30))
    source_document_id = Column(Integer, ForeignKey("documents.id"))
    source_page = Column(Integer)
    raw_record_id = Column(Integer, ForeignKey("raw_records.id"))
    extraction_ts = Column(DateTime, default=now)
    extraction_confidence = Column(Float)
    quality_status = Column(String(20), default="ok")
    quality_notes = Column(Text)
    is_canonical = Column(Boolean, default=True)
    signature = Column(String(400))
    depth = Column(Integer, default=0)
    lower = Column(Float)
    upper = Column(Float)
    run_id = Column(Integer)
    variable = relationship("Variable")
    geography = relationship("Geography")
    document = relationship("Document")
    __table_args__ = (Index("ix_dp_var_geo", "variable_id", "geography_id", "period"),
                      Index("ix_dp_sig", "signature"))


class Lineage(Base):
    __tablename__ = "lineage"
    id = Column(Integer, primary_key=True)
    child_id = Column(String(20), ForeignKey("data_points.id"), nullable=False, index=True)
    parent_id = Column(String(20), ForeignKey("data_points.id"), nullable=False, index=True)
    role = Column(String(60))


class Methodology(Base):
    __tablename__ = "methodologies"
    datapoint_id = Column(String(20), ForeignKey("data_points.id"), primary_key=True)
    doc = Column(JSON)


class QualityIssue(Base):
    __tablename__ = "quality_issues"
    id = Column(Integer, primary_key=True)
    datapoint_id = Column(String(20), ForeignKey("data_points.id"))
    issue_type = Column(String(30))
    detail = Column(Text)
    related = Column(JSON)


class Relationship(Base):
    __tablename__ = "relationships"
    id = Column(Integer, primary_key=True)
    var_a = Column(String(200))
    var_b = Column(String(200))
    kind = Column(String(40))
    method = Column(String(80))
    estimate = Column(Float)
    p_value = Column(Float)
    n = Column(Integer)
    evidence_level = Column(String(40))
    source = Column(String(10))
    detail = Column(JSON)


class ModelRun(Base):
    __tablename__ = "model_runs"
    id = Column(Integer, primary_key=True)
    question_id = Column(Integer)
    name = Column(String(200))
    family = Column(String(60))
    objective = Column(Text)
    dependent = Column(String(200))
    independents = Column(JSON)
    params = Column(JSON)
    metrics = Column(JSON)
    diagnostics = Column(JSON)
    status = Column(String(20))
    reason = Column(Text)
    version = Column(String(20))
    ts = Column(DateTime, default=now)
    run_id = Column(Integer)


class AnalysisResult(Base):
    __tablename__ = "analysis_results"
    id = Column(Integer, primary_key=True)
    analysis_type = Column(String(60))
    name = Column(String(300))
    payload = Column(JSON)
    ts = Column(DateTime, default=now)
    run_id = Column(Integer)


class ResearchQuestion(Base):
    __tablename__ = "research_questions"
    id = Column(Integer, primary_key=True)
    text = Column(Text)
    objective_type = Column(String(40))
    dependent = Column(String(200))
    independents = Column(JSON)
    hypothesis = Column(JSON)
    status = Column(String(20))
    result = Column(JSON)
    source = Column(String(20))


_engine = None
_Session = None


def get_engine(url: str | None = None):
    global _engine, _Session
    if _engine is None or url:
        _engine = create_engine(url or DB_URL, future=True)
        _Session = sessionmaker(bind=_engine, expire_on_commit=False, future=True)
    return _engine


def session():
    get_engine()
    return _Session()


def init_db(reset: bool = False, url: str | None = None):
    eng = get_engine(url)
    if reset:
        Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    return eng
