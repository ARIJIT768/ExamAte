import re
from dataclasses import dataclass, field

from academics.schemas import ExamBlueprintSchema
from .schemas import QuestionPaperSchema

WORD_RE = re.compile(r"[a-zA-Z0-9]+")


def _token_set(text: str) -> set[str]:
    return {w.lower() for w in WORD_RE.findall(text or "") if len(w) > 2}


def _jaccard_similarity(a: str, b: str) -> float:
    ta, tb = _token_set(a), _token_set(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


@dataclass
class PaperValidationResult:
    is_valid: bool
    failed_section_indices: list[int] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    unit_coverage: list[int] = field(default_factory=list)
    duplicate_pairs: list[tuple[str, str]] = field(default_factory=list)
    verified_citation_count: int = 0
    stripped_citation_count: int = 0

    def to_dict(self) -> dict:
        return {
            "is_valid": self.is_valid,
            "failed_section_indices": self.failed_section_indices,
            "errors": self.errors,
            "warnings": self.warnings,
            "unit_coverage": self.unit_coverage,
            "duplicate_pairs": self.duplicate_pairs,
            "verified_citation_count": self.verified_citation_count,
            "stripped_citation_count": self.stripped_citation_count,
        }


def validate_question_paper(
    paper: QuestionPaperSchema,
    blueprint: ExamBlueprintSchema,
    valid_chunk_ids: set[str] | None = None,
    expected_units: list[int] | None = None,
    source_grounded: bool = True,
) -> PaperValidationResult:
    """
    Deterministic validation of AI-generated question paper against ExamBlueprintSchema:
    1. Marks math check: sum(required_attempts * marks_each) == maximum_marks
    2. Section count, question_count, and per-question marks check
    3. Unit/module coverage check
    4. Duplicate / near-duplicate question detection (Jaccard >= 0.78)
    5. Source-chunk citation verification (strips any unverified chunk_id)
    """
    errors: list[str] = []
    warnings: list[str] = []
    failed_sections: list[int] = []

    if len(paper.sections) != len(blueprint.sections):
        errors.append(
            f"Expected {len(blueprint.sections)} sections, received {len(paper.sections)}."
        )
        failed_sections = list(range(len(blueprint.sections)))

    computed_total = 0
    all_questions: list[tuple[str, str]] = []
    covered_units: set[int] = set()
    verified_cites = 0
    stripped_cites = 0

    for idx, bp_sec in enumerate(blueprint.sections):
        computed_total += bp_sec.section_total_marks
        if idx >= len(paper.sections):
            continue

        gen_sec = paper.sections[idx]
        sec_ok = True

        if len(gen_sec.questions) != bp_sec.question_count:
            errors.append(
                f"Section '{bp_sec.name}': expected {bp_sec.question_count} questions, "
                f"got {len(gen_sec.questions)}."
            )
            sec_ok = False

        if gen_sec.marks_each != bp_sec.marks_each:
            gen_sec.marks_each = bp_sec.marks_each
        if gen_sec.required_attempts != bp_sec.required_attempts:
            gen_sec.required_attempts = bp_sec.required_attempts
        if gen_sec.question_count != bp_sec.question_count:
            gen_sec.question_count = bp_sec.question_count

        for q in gen_sec.questions:
            if q.marks != bp_sec.marks_each:
                errors.append(
                    f"Question '{q.question_number}' in '{bp_sec.name}' has {q.marks} marks, "
                    f"expected {bp_sec.marks_each}."
                )
                sec_ok = False

            if q.unit_number is not None:
                covered_units.add(q.unit_number)

            # Verify source chunk IDs against retrieved permission-filtered chunks
            if valid_chunk_ids is not None:
                kept = []
                for cid in q.source_chunk_ids:
                    if cid in valid_chunk_ids:
                        kept.append(cid)
                        verified_cites += 1
                    else:
                        stripped_cites += 1
                q.source_chunk_ids = kept
                if source_grounded and valid_chunk_ids and not kept:
                    warnings.append(
                        f"Question '{q.question_number}' has no verified source_chunk_ids."
                    )

            all_questions.append((q.question_number, q.question_text))

        if not sec_ok and idx not in failed_sections:
            failed_sections.append(idx)

    if computed_total != blueprint.maximum_marks or paper.maximum_marks != blueprint.maximum_marks:
        if computed_total == blueprint.maximum_marks:
            paper.maximum_marks = blueprint.maximum_marks
        else:
            errors.append(
                f"Blueprint marks mismatch: computed {computed_total} vs maximum {blueprint.maximum_marks}."
            )

    # Duplicate / near-duplicate question detection
    duplicates: list[tuple[str, str]] = []
    for i in range(len(all_questions)):
        for j in range(i + 1, len(all_questions)):
            sim = _jaccard_similarity(all_questions[i][1], all_questions[j][1])
            if sim >= 0.78:
                duplicates.append((all_questions[i][0], all_questions[j][0]))
                errors.append(
                    f"Duplicate/near-duplicate questions detected: {all_questions[i][0]} and {all_questions[j][0]}."
                )

    if expected_units:
        missing_units = [u for u in expected_units if u not in covered_units]
        if missing_units:
            warnings.append(f"Syllabus units not covered in generated paper: {missing_units}")

    return PaperValidationResult(
        is_valid=len(errors) == 0,
        failed_section_indices=failed_sections,
        errors=errors,
        warnings=warnings,
        unit_coverage=sorted(covered_units),
        duplicate_pairs=duplicates,
        verified_citation_count=verified_cites,
        stripped_citation_count=stripped_cites,
    )
