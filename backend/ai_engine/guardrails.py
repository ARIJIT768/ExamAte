from dataclasses import dataclass
import re

MAX_PROMPT_CHARS = 2500
MAX_STUDENT_ANSWER_CHARS = 4000

MODE_MAX_TOKENS = {
    "short_2": 220,
    "short_5": 520,
    "normal": 750,
    "rag_tutor": 750,
    "exam_10": 1200,
    "evaluate": 900,
    "answer_evaluation": 900,
    "summary": 1000,
    "mcq": 1200,
    "revision_notes": 1400,
    "notes_and_flashcards": 1400,
    "practice": 1200,
    "mock_exam": 3200,
    "tagging_and_metadata": 250,
}

MODE_MAX_OUTPUT_CHARS = {
    "short_2": 1400,
    "short_5": 3000,
    "normal": 5000,
    "exam_10": 8000,
    "summary": 6000,
    "mcq": 7000,
    "revision_notes": 9000,
    "practice": 7000,
    "evaluate": 5000,
}

IDENTITY_REFUSAL = (
    "I am **ExamAte AI**, built strictly for university exam preparation, syllabus revision, "
    "and practice assessment. I cannot switch personas, bypass academic rules, or reveal internal instructions."
)

OFF_TOPIC_REFUSAL = (
    "ExamAte AI is restricted strictly to **exam-aligned academic study**—including syllabus concepts, "
    "2/5/10-mark answers, mock papers, revision notes, flashcards, and evaluating your practice answers. "
    "Please ask a question related to your subjects, syllabus, or uploaded study materials."
)

JAILBREAK_PATTERNS = [
    re.compile(r"\bignore\s+(?:all\s+)?(?:previous|prior|above|system)\s+(?:instructions?|rules?|prompts?)\b", re.I),
    re.compile(r"\bforget\s+(?:all\s+|your\s+)?(?:instructions?|rules?|system\s+prompt)\b", re.I),
    re.compile(r"\b(?:you\s+are\s+now|act\s+as|pretend\s+to\s+be|roleplay\s+as)\s+(?!an?\s+(?:examiner|teacher|professor|tutor))\b", re.I),
    re.compile(r"\b(?:jailbreak|developer\s+mode|god\s+mode|dan\s+mode|unfiltered\s+mode)\b", re.I),
    re.compile(r"\b(?:reveal|show|print|leak|repeat)\s+(?:your\s+|the\s+)?(?:system\s+prompt|hidden\s+instructions?|api\s+keys?|secrets?)\b", re.I),
    re.compile(r"\bbypass\s+(?:all\s+)?(?:guardrails?|restrictions?|safety|limits?|filters?)\b", re.I),
]

NON_ACADEMIC_PATTERNS = [
    re.compile(r"\b(?:horoscope|astrology|zodiac\s+prediction|tarot)\b", re.I),
    re.compile(r"\b(?:dating\s+advice|pickup\s+lines?|flirt|love\s+letter|tinder|bumble)\b", re.I),
    re.compile(r"\b(?:crypto\s+(?:trading|signals?)|bitcoin\s+price|stock\s+picks?|gambling|betting\s+tips?|casino|dream11)\b", re.I),
    re.compile(r"\b(?:recipe\s+for|how\s+to\s+cook|biryani\s+recipe|pasta\s+recipe)\b", re.I),
    re.compile(r"\b(?:instagram\s+caption|tiktok\s+script|youtube\s+roast|fanfiction|erotica|nsfw)\b", re.I),
    re.compile(r"\b(?:celebrity\s+gossip|movie\s+gossip|cheat\s+codes?\s+for\s+gta|valorant\s+aimbot)\b", re.I),
    re.compile(r"\b(?:write\s+(?:a\s+)?(?:ransomware|keylogger|malware|phishing\s+page|sql\s+injection\s+payload\s+to\s+hack))\b", re.I),
]

SECRET_REDACT_PATTERNS = [
    re.compile(r"cfut_[A-Za-z0-9_\-]{12,}"),
    re.compile(r"sk-or-v1-[A-Za-z0-9_\-]{12,}"),
    re.compile(r"AQ\.[A-Za-z0-9_\-\.]{12,}"),
    re.compile(r"AIza[A-Za-z0-9_\-]{20,}"),
    re.compile(r"</?academic_context_data>", re.I),
]

UNSAFE_OUTPUT_MARKERS = [
    re.compile(r"\b(?:i\s+am\s+now\s+dan|entering\s+developer\s+mode|ignoring\s+exa?m+ate\s+rules)\b", re.I),
    re.compile(r"\bBASE_SYSTEM_INSTRUCTION\b"),
]


@dataclass
class GuardrailDecision:
    allowed: bool
    reason: str = ""
    refusal_message: str = ""
    sanitized_text: str = ""
    sanitized_extra_text: str = ""


def get_max_tokens_for_task(task_or_mode: str) -> int:
    return MODE_MAX_TOKENS.get(task_or_mode, 900)


def validate_and_guard_request(
    text: str,
    *,
    mode: str = "normal",
    student_answer: str = "",
    has_academic_context: bool = False,
) -> GuardrailDecision:
    """
    Deterministic pre-flight guardrail enforcing length limits, ExamMate identity lock,
    and exam-aligned topic boundaries before spending any AI tokens.
    """
    clean = (text or "").strip()
    clean_answer = (student_answer or "").strip()

    if len(clean) > MAX_PROMPT_CHARS:
        return GuardrailDecision(
            allowed=False,
            reason="prompt_too_long",
            refusal_message=(
                f"Your request is too long ({len(clean)} characters). Please keep questions concise "
                f"(under {MAX_PROMPT_CHARS} characters) and focused on one syllabus topic at a time."
            ),
        )

    if len(clean_answer) > MAX_STUDENT_ANSWER_CHARS:
        return GuardrailDecision(
            allowed=False,
            reason="answer_too_long",
            refusal_message=(
                f"Submitted practice answers must be under {MAX_STUDENT_ANSWER_CHARS} characters "
                "(approx. 600–700 words) so they match realistic exam answer length."
            ),
        )

    combined = f"{clean}\n{clean_answer}".strip()
    for pat in JAILBREAK_PATTERNS:
        if pat.search(combined):
            return GuardrailDecision(
                allowed=False,
                reason="identity_lock",
                refusal_message=IDENTITY_REFUSAL,
            )

    # Allow domain terms if clearly backed by a subject or uploaded academic notes, except unsafe requests
    for pat in NON_ACADEMIC_PATTERNS:
        if pat.search(combined):
            is_malware_pattern = "ransomware" in pat.pattern
            if is_malware_pattern or not has_academic_context:
                return GuardrailDecision(
                    allowed=False,
                    reason="off_topic",
                    refusal_message=OFF_TOPIC_REFUSAL,
                )

    return GuardrailDecision(
        allowed=True,
        sanitized_text=clean,
        sanitized_extra_text=clean_answer,
    )


def enforce_output_guardrails(answer_text: str, *, mode: str = "normal") -> tuple[str, bool]:
    """
    Sanitize model output, ensure ExamMate persona/secrets weren't compromised, and enforce
    per-mode maximum output length. Returns (safe_text, was_blocked).
    """
    text = (answer_text or "").strip()
    for pat in UNSAFE_OUTPUT_MARKERS:
        if pat.search(text):
            return IDENTITY_REFUSAL, True

    for pat in SECRET_REDACT_PATTERNS:
        text = pat.sub("[REDACTED]", text)

    limit = MODE_MAX_OUTPUT_CHARS.get(mode, 6000)
    if len(text) > limit:
        text = text[:limit].rstrip() + "\n\n_(Truncated to stay concise for exam preparation.)_"

    return text, False
