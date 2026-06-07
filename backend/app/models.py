from sqlalchemy import Column
from sqlalchemy import Float
from sqlalchemy import Integer
from sqlalchemy import String

from app.database import Base


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True)

    original_filename = Column(String, nullable=False)
    stored_filename = Column(String, nullable=False)

    suggested_name = Column(String, nullable=True)

    status = Column(String, default="uploaded")
    confidence = Column(Float, default=0.0)

    file_type = Column(String, nullable=True)
    file_size = Column(Integer, nullable=True)