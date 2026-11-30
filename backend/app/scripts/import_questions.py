"""Admin-only structured question import with dry-run, deduplication, and transaction rollback."""

import argparse
import json
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import select

from app.db.models import Question, QuestionTopic, Topic
from app.db.session import SessionFactory


class ImportQuestion(BaseModel):
    """Strict import record for an original or authorised reviewed question."""

    stable_key: str = Field(min_length=3, max_length=100)
    version: int = Field(ge=1)
    topic_id: UUID
    difficulty: int = Field(ge=1, le=5)
    marks: int = Field(ge=1, le=50)
    content: str = Field(min_length=3, max_length=5000)
    answer: str = Field(min_length=1, max_length=5000)
    solution: str = Field(min_length=1, max_length=10000)
    rights_status: Literal["original", "authorised"]


def main() -> None:
    """Validate and atomically import a JSON array; `--dry-run` always rolls back."""
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    records = [
        ImportQuestion.model_validate(item)
        for item in json.loads(args.path.read_text(encoding="utf-8"))
    ]
    duplicates = {
        (record.stable_key, record.version)
        for record in records
        if sum(
            1
            for candidate in records
            if (candidate.stable_key, candidate.version) == (record.stable_key, record.version)
        )
        > 1
    }
    if duplicates:
        raise SystemExit(f"Duplicate stable_key/version records: {sorted(duplicates)}")
    with SessionFactory() as session:
        try:
            for record in records:
                if session.scalar(
                    select(Question.id).where(
                        Question.stable_key == record.stable_key, Question.version == record.version
                    )
                ):
                    raise ValueError(
                        f"Question already exists: {record.stable_key} v{record.version}"
                    )
                if session.get(Topic, record.topic_id) is None:
                    raise ValueError(f"Unknown topic: {record.topic_id}")
                question = Question(
                    **record.model_dump(exclude={"topic_id"}),
                    diagram_refs=[],
                    review_state="reviewed",
                )
                session.add(question)
                session.flush()
                session.add(
                    QuestionTopic(
                        question_id=question.id, topic_id=record.topic_id, is_primary=True
                    )
                )
            if args.dry_run:
                session.rollback()
                print(f"Dry run valid: {len(records)} records; transaction rolled back.")
            else:
                session.commit()
                print(f"Imported {len(records)} reviewed questions.")
        except Exception:
            session.rollback()
            raise


if __name__ == "__main__":
    main()
