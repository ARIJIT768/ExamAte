import ast
import math
import operator
import re
from typing import Iterable

from academics.models import ExamPattern, Subject

MATH_CALLABLES = {
    "sqrt": math.sqrt,
    "log": math.log,
    "log2": math.log2,
    "log10": math.log10,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "ceil": math.ceil,
    "floor": math.floor,
    "factorial": math.factorial,
    "comb": math.comb,
    "perm": math.perm,
    "gcd": math.gcd,
    "abs": abs,
    "round": round,
    "pow": pow,
}

MATH_CONSTANTS = {
    "pi": math.pi,
    "e": math.e,
}

SAFE_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

SAFE_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

CALC_PREFIX_RE = re.compile(
    r"^\s*(?:calc(?:ulate)?|compute|eval(?:uate)?|what\s+is|=)\s*(.+?)\s*\??$",
    re.IGNORECASE,
)
PURE_MATH_RE = re.compile(r"^[0-9a-zA-Z_+\-*/%().,^\s]+$")

SYLLABUS_INTENT_RE = re.compile(
    r"\b(syllabus|units?|modules?|topics?|credits?|weightage|contact\s+hours|"
    r"learning\s+outcomes?|exam\s+pattern|marks\s+distribution|blueprint)\b",
    re.IGNORECASE,
)

PDF_SEARCH_INTENT_RE = re.compile(
    r"\b(find\s+in\s+(?:my\s+)?(?:notes|pdfs?|documents?)|search\s+(?:my\s+)?(?:notes|pdfs?)|"
    r"quote\s+from|where\s+(?:is|does)\s+.+\s+(?:appear|mentioned))\b",
    re.IGNORECASE,
)


def _eval_ast(node: ast.AST):
    if isinstance(node, ast.Expression):
        return _eval_ast(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.Name) and node.id in MATH_CONSTANTS:
        return MATH_CONSTANTS[node.id]
    if isinstance(node, ast.UnaryOp) and type(node.op) in SAFE_UNARY_OPS:
        return SAFE_UNARY_OPS[type(node.op)](_eval_ast(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in SAFE_BIN_OPS:
        right = _eval_ast(node.right)
        if isinstance(node.op, ast.Pow) and isinstance(right, (int, float)) and abs(right) > 1000:
            raise ValueError("Exponent too large")
        return SAFE_BIN_OPS[type(node.op)](_eval_ast(node.left), right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        fn_name = node.func.id
        if fn_name in MATH_CALLABLES and not node.keywords:
            args = [_eval_ast(a) for a in node.args]
            return MATH_CALLABLES[fn_name](*args)
    raise ValueError("Unsupported expression")


def try_calculator_tool(question: str) -> str | None:
    """Solve deterministic arithmetic & standard math functions locally with zero AI calls."""
    text = (question or "").strip()
    if not text or len(text) > 160:
        return None

    m = CALC_PREFIX_RE.match(text)
    expr = m.group(1) if m else text
    expr = expr.replace("^", "**").strip()
    if not PURE_MATH_RE.match(expr):
        return None

    # Require at least one operator or supported math function so normal English words aren't evaluated
    has_operator = any(op in expr for op in ("+", "-", "*", "/", "%", "**", "("))
    if not has_operator:
        return None

    try:
        tree = ast.parse(expr, mode="eval")
        result = _eval_ast(tree)
    except Exception:
        return None

    if isinstance(result, float):
        formatted = f"{result:.6g}" if abs(result) >= 1e-6 else f"{result}"
    else:
        formatted = str(result)

    return f"**Result:** `{formatted}`\n\nComputed locally without using AI points (`{expr}`)."


def try_syllabus_tool(
    question: str,
    *,
    user=None,
    subject: Subject | None = None,
    mode: str = "normal",
    document_ids: list[str] | None = None,
) -> str | None:
    """
    Answer deterministic syllabus, unit weightage, learning-outcome, and university exam-pattern
    questions directly from the database without calling an external LLM.
    """
    if mode != "normal" or document_ids:
        return None
    text = (question or "").strip()
    if not text or not SYLLABUS_INTENT_RE.search(text):
        return None

    lower = text.lower()
    if any(k in lower for k in ("exam pattern", "marks distribution", "blueprint")):
        uni_id = getattr(getattr(user, "profile", None), "university_id", None)
        qs = ExamPattern.objects.all()
        if uni_id:
            qs = qs.filter(university_id=uni_id)
        patterns = list(qs.order_by("-total_marks")[:4])
        if not patterns:
            return None
        lines = ["### Official University Exam Formats"]
        for pat in patterns:
            lines.append(
                f"- **{pat.name}** — {pat.total_marks} Total Marks "
                f"({pat.external_marks} Written + {pat.internal_marks} Internal) · {pat.duration_minutes} mins"
            )
            bp = pat.blueprint if hasattr(pat, "blueprint") else None
            if getattr(bp, "sections", None):
                for sec in bp.sections:
                    lines.append(
                        f"  - {sec.name}: {sec.required_attempts}/{sec.question_count} questions × {sec.marks_each} marks"
                    )
        return "\n".join(lines)

    target_subject = subject
    if target_subject is None:
        # Match subject by code or name inside the query
        for cand in Subject.objects.prefetch_related("units", "units__learning_outcomes").all()[:60]:
            if cand.code.lower() in lower or cand.name.lower() in lower:
                target_subject = cand
                break

    if target_subject is None:
        return None

    units = list(
        target_subject.units.prefetch_related("learning_outcomes").order_by("unit_number")
    )
    if not units:
        return None

    lines = [
        f"### {target_subject.code} · {target_subject.name}",
        f"Credits: **{target_subject.credits}**" + (f" — {target_subject.description}" if target_subject.description else ""),
    ]
    for unit in units:
        topics = ", ".join(unit.topics or [])
        lines.append(
            f"- **Unit {unit.unit_number}: {unit.title}** ({unit.weightage_percent}% weightage, {unit.contact_hours} hrs)"
        )
        if topics:
            lines.append(f"  - Topics: {topics}")
        los = list(unit.learning_outcomes.all())
        if los:
            lines.append(
                "  - Outcomes: " + "; ".join(f"{lo.code}: {lo.description}" for lo in los[:3])
            )
    return "\n".join(lines)


def format_extractive_pdf_answer(question: str, chunks: Iterable) -> str | None:
    """
    Build a concise page-cited answer directly from retrieved local PDF chunks using
    zero external AI tokens. Used for explicit search/quote queries or when AI quota is unavailable.
    """
    chunk_list = list(chunks)
    if not chunk_list:
        return None

    lines = [f"Found **{len(chunk_list)}** relevant passages in your study materials for _{question}_:"]
    for src in chunk_list[:5]:
        excerpt = (getattr(src, "snippet", "") or "").strip()
        if not excerpt and getattr(src, "chunk", None):
            excerpt = (src.chunk.content or "")[:280].strip()
        lines.append(
            f"- **{src.document_name} (Page {src.page_number})**: {excerpt} [Source: {src.document_name}, Page {src.page_number}]"
        )
    return "\n".join(lines)


def is_explicit_pdf_search(question: str) -> bool:
    return bool(PDF_SEARCH_INTENT_RE.search(question or ""))
