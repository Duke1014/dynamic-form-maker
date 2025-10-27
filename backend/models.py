from pydantic import BaseModel
from typing import List, Dict
from sqlalchemy import Column, Integer, String
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()

class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)

class QuestionSet(BaseModel):
    email: str
    num_questions: int
    questions: List[str]

class Answer(BaseModel):
    email: str
    answers: Dict[str, str]  # question: answer