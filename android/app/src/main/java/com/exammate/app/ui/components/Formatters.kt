package com.exammate.app.ui.components

fun formatDocStatus(status: String): String = when (status.lowercase()) {
    "completed" -> "Ready"
    "pending", "queued" -> "Queued"
    "processing", "running" -> "Processing"
    "failed" -> "Failed"
    "scanned_unsupported" -> "Needs OCR"
    else -> "Pending"
}

fun formatDocCategory(category: String): String = when (category.lowercase()) {
    "notes" -> "Notes"
    "pyq" -> "Past Paper"
    "university_paper" -> "University Paper"
    "syllabus" -> "Syllabus"
    "reference" -> "Reference"
    "assignment" -> "Assignment"
    else -> "Document"
}

fun formatTaskName(taskClass: String): String = when (taskClass.lowercase()) {
    "rag_tutor" -> "AI Tutor"
    "mock_exam" -> "Mock Paper"
    "notes_and_flashcards" -> "Study Notes & Cards"
    "answer_evaluation" -> "Answer Evaluation"
    "embedding" -> "PDF Indexing"
    "ocr" -> "OCR Scan"
    else -> "Study Action"
}

fun formatExportType(exportType: String): String = when (exportType.lowercase()) {
    "question_paper" -> "Mock Paper PDF"
    "generated_note" -> "Study Notes PDF"
    "answer_key" -> "Answer Key PDF"
    else -> "Study PDF"
}

fun stripMarkdown(text: String): String = text
    .replace(Regex("```[a-zA-Z]*\\n?"), "")
    .replace("```", "")
    .replace("**", "")
    .replace("__", "")
    .replace("`", "")
    .replace(Regex("(?m)^#{1,6}\\s+"), "")
    .replace("\\*", "*")
    .replace("\\_", "_")
    .trim()

fun safeLabel(value: String?): String? =
    value?.takeIf { it.isNotBlank() && !it.contains("method-wrapper") && !it.contains("NoneType") }
