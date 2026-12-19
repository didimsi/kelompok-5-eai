
from sqlalchemy import Column, Integer, String, Text
from database import Base

class Loan(Base):
    __tablename__ = "loans"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(String, nullable=False)
    student_name = Column(String, nullable=False)
    asset_id = Column(Integer, nullable=False)
    quantity = Column(Integer, default=1)
    purpose = Column(String, nullable=False)
    status = Column(String, default="pending")
    created_at = Column(String, nullable=False)

class ProcessedLoanEvent(Base):
    __tablename__ = "processed_loan_events"

    id = Column(Integer, primary_key=True, index=True)
    loan_id = Column(Integer, unique=True, nullable=False)


class OutboxEvent(Base):
    __tablename__ = "outbox_events"

    id = Column(Integer, primary_key=True, index=True)
    message_id = Column(String, unique=True, nullable=False)
    correlation_id = Column(String, nullable=False)
    event_type = Column(String, nullable=False)
    routing_key = Column(String, nullable=False)
    payload = Column(Text, nullable=False)
    status = Column(String, default="pending", nullable=False)
    retry_count = Column(Integer, default=0, nullable=False)
    created_at = Column(String, nullable=False)
    published_at = Column(String, nullable=True)
    last_error = Column(Text, nullable=True)

class InboxEvent(Base):
    __tablename__ = "inbox_events"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(String, unique=True, nullable=False)
    event_type = Column(String, nullable=False)
    payload = Column(Text, nullable=False)
    status = Column(String, default="processed", nullable=False)
    received_at = Column(String, nullable=False)
    processed_at = Column(String, nullable=True)


class LoanStatusProjection(Base):
    __tablename__ = "loan_status_projections"

    loan_id = Column(Integer, primary_key=True)
    correlation_id = Column(String, nullable=False)
    status = Column(String, nullable=False)

    aggregate_version = Column(
        Integer, nullable=False
    )

    updated_at = Column(String, nullable=False)
