from pydantic import BaseModel


class Example(BaseModel):
    danish: str
    ukrainian: str
    audio: str | None


class Word(BaseModel):
    slug: str
    word: str
    part_of_speech: str
    ipa: str | None
    ukrainian: str
    audio: str | None
    examples: list[Example]


class Topic(BaseModel):
    slug: str
    name: str
    section: str
    word_slugs: list[str]
