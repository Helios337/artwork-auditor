from pydantic import BaseModel, Field


class ChatAskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class ChatAnswer(BaseModel):
    answer: str
    citations: list[dict] = []
    provider: str = "deterministic"
    model: str | None = None
