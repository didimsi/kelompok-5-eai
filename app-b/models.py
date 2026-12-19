
from sqlalchemy import Column, Integer, String, Text
from database import Base


class Asset(Base):
    __tablename__ = "assets"

    id = Column(Integer, primary_key=True, index=True)
    asset_code = Column(String, unique=True, nullable=False)
    name = Column(String, nullable=False)
    category = Column(String)
    total_stock = Column(Integer, default=0)
    available_stock = Column(Integer, default=0)
    condition = Column(String, default="Baik")
    location = Column(String)


class ProcessedLoanEvent(Base):
    __tablename__ = "processed_loan_events"

    id = Column(Integer, primary_key=True, index=True)
    loan_id = Column(Integer, unique=True, nullable=False)


class ProcessedLoanCancellation(Base):
    __tablename__ = "processed_loan_cancellations"

    id = Column(Integer, primary_key=True, index=True)
    loan_id = Column(Integer, unique=True, nullable=False)

class AssetOutboxEvent(Base):
    __tablename__ = "asset_outbox_events"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(String, unique=True, nullable=False)
    event_type = Column(String, nullable=False)
    payload = Column(Text, nullable=False)
    status = Column(String, default="pending", nullable=False)
    retry_count = Column(Integer, default=0, nullable=False)
    created_at = Column(String, nullable=False)
    published_at = Column(String, nullable=True)
    last_error = Column(Text, nullable=True)


class LoanRequest(Base):
    __tablename__ = "loan_requests"

    loan_id = Column(Integer, primary_key=True)
    message_id = Column(String, unique=True, nullable=False)
    correlation_id = Column(String, nullable=False)

    student_id = Column(String, nullable=False)
    student_name = Column(String, nullable=False)

    asset_id = Column(Integer, nullable=False)
    quantity = Column(Integer, nullable=False)
    purpose = Column(Text, nullable=False)

    status = Column(String, default="pending", nullable=False)

    aggregate_version = Column(
        Integer, default=1, nullable=False
    )

    created_at = Column(String, nullable=False)
    updated_at = Column(String, nullable=False)
