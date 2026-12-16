
from sqlalchemy import Column, Integer, String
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
