from pgvector.sqlalchemy import Vector
from sqlalchemy import Enum, ForeignKey, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    type_annotation_map = {str: Text}


PartOfSpeech = Enum(
    "navneord",
    "udsagnsord",
    "tillægsord",
    "biord",
    "stedord",
    "talord",
    "forholdsord",
    "bindeord",
    "udråbsord",
    name="part_of_speech",
)

# Relations from DanNet: broader word (spaghetti -> pasta), part (guitar -> krop),
# same meaning (firma <-> virksomhed, stored both ways), topic area (lån -> økonomi)
RelationType = Enum("broader", "part", "same_meaning", "topic", name="relation_type")


class Word(Base):
    __tablename__ = "words"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(unique=True)
    word: Mapped[str]
    part_of_speech: Mapped[str] = mapped_column(PartOfSpeech)
    ipa: Mapped[str | None]
    ukrainian: Mapped[str]
    audio: Mapped[str | None]
    # Id of the base word in COR or COR.EXT, e.g. COR.41457 or COR.EXT.138379
    cor_id: Mapped[str | None]
    # Frequencies on the Zipf scale
    dsl_zipf: Mapped[float | None]
    subtitle_zipf: Mapped[float | None]
    wordfreq_zipf: Mapped[float | None]
    # Meaning as 500 numbers from DSL word2vec; close vectors mean close meanings
    vector: Mapped[list[float] | None] = mapped_column(Vector(500))

    examples: Mapped[list["Example"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True
    )


class Example(Base):
    __tablename__ = "examples"

    id: Mapped[int] = mapped_column(primary_key=True)
    word_id: Mapped[int] = mapped_column(ForeignKey("words.id", ondelete="CASCADE"), index=True)
    danish: Mapped[str]
    ukrainian: Mapped[str]
    audio: Mapped[str | None]


class Topic(Base):
    __tablename__ = "topics"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    section: Mapped[str]


class WordTopic(Base):
    __tablename__ = "word_topics"

    word_id: Mapped[int] = mapped_column(
        ForeignKey("words.id", ondelete="CASCADE"), primary_key=True
    )
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class PhraseWord(Base):
    """Words a phrase is made of, e.g. at tage toget -> at tage, et tog."""

    __tablename__ = "phrase_words"

    phrase_id: Mapped[int] = mapped_column(
        ForeignKey("words.id", ondelete="CASCADE"), primary_key=True
    )
    word_id: Mapped[int] = mapped_column(
        ForeignKey("words.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class WordRelation(Base):
    """Relations between words from DanNet, e.g. spaghetti -> pasta"""

    __tablename__ = "word_relations"

    word_id: Mapped[int] = mapped_column(
        ForeignKey("words.id", ondelete="CASCADE"), primary_key=True
    )
    related_id: Mapped[int] = mapped_column(
        ForeignKey("words.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    type: Mapped[str] = mapped_column(RelationType, primary_key=True)


class WordForm(Base):
    __tablename__ = "word_forms"

    word_id: Mapped[int] = mapped_column(
        ForeignKey("words.id", ondelete="CASCADE"), primary_key=True
    )
    # COR label, e.g. sb.fk.pl.best = noun, common gender, plural, definite
    tag: Mapped[str] = mapped_column(primary_key=True)
    form: Mapped[str] = mapped_column(primary_key=True)
