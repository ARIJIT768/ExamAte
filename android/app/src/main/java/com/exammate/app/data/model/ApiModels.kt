package com.exammate.app.data.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement

@Serializable
data class PaginatedResponse<T>(
    val count: Int = 0,
    val next: String? = null,
    val previous: String? = null,
    val results: List<T> = emptyList()
)

@Serializable
data class LoginRequest(
    val email: String,
    val password: String
)

@Serializable
data class RegisterRequest(
    val email: String,
    @SerialName("full_name") val fullName: String,
    val password: String,
    val university: String? = null,
    val college: String? = null,
    val course: String? = null,
    @SerialName("current_semester") val currentSemester: String? = null,
    @SerialName("enrollment_id") val enrollmentId: String = "",
    @SerialName("dpdp_consent_accepted") val dpdpConsentAccepted: Boolean = true,
    @SerialName("is_adult_attested") val isAdultAttested: Boolean = true
)

@Serializable
data class RefreshRequest(val refresh: String)

@Serializable
data class RefreshResponse(
    val access: String,
    val refresh: String? = null
)

@Serializable
data class LogoutRequest(val refresh: String)

@Serializable
data class DeleteAccountRequest(val password: String)

@Serializable
data class AuthResponse(
    val access: String,
    val refresh: String,
    val user: UserDto
)

@Serializable
data class StudentProfileDto(
    val id: String,
    val university: String? = null,
    @SerialName("university_name") val universityName: String? = null,
    val regulation: String? = null,
    @SerialName("regulation_code") val regulationCode: String? = null,
    val college: String? = null,
    @SerialName("college_name") val collegeName: String = "",
    val course: String? = null,
    @SerialName("course_name") val courseName: String? = null,
    @SerialName("current_semester") val currentSemester: String? = null,
    @SerialName("semester_name") val semesterName: String? = null,
    @SerialName("semester_number") val semesterNumber: Int = 0,
    @SerialName("enrollment_id") val enrollmentId: String = "",
    @SerialName("preferred_subject_ids") val preferredSubjectIds: List<String> = emptyList(),
    @SerialName("updated_at") val updatedAt: String = ""
)

@Serializable
data class UserDto(
    val id: String,
    val email: String,
    @SerialName("full_name") val fullName: String,
    val role: String = "student",
    @SerialName("is_email_verified") val isEmailVerified: Boolean = false,
    @SerialName("dpdp_consent_accepted") val dpdpConsentAccepted: Boolean = false,
    @SerialName("is_adult_attested") val isAdultAttested: Boolean = false,
    @SerialName("date_joined") val dateJoined: String = "",
    val profile: StudentProfileDto? = null
)

@Serializable
data class UpdateProfileRequest(
    @SerialName("full_name") val fullName: String? = null,
    val university: String? = null,
    val course: String? = null,
    @SerialName("current_semester") val currentSemester: String? = null,
    @SerialName("enrollment_id") val enrollmentId: String? = null
)

@Serializable
data class UniversityDto(
    val id: String,
    val name: String,
    @SerialName("short_name") val shortName: String,
    val code: String,
    val location: String = ""
)

@Serializable
data class CourseDto(
    val id: String,
    val university: String,
    @SerialName("university_name") val universityName: String = "",
    val name: String,
    val code: String,
    val branch: String = "",
    @SerialName("total_semesters") val totalSemesters: Int = 8
)

@Serializable
data class SemesterDto(
    val id: String,
    val course: String,
    @SerialName("course_name") val courseName: String = "",
    val number: Int,
    val name: String
)

@Serializable
data class UnitDto(
    val id: String,
    @SerialName("unit_number") val unitNumber: Int = 1,
    val title: String,
    val description: String = "",
    val topics: List<String> = emptyList(),
    @SerialName("weightage_percent") val weightagePercent: Int = 0
)

@Serializable
data class SyllabusModuleDto(
    val module: Int = 1,
    val title: String = "",
    val topics: String = ""
)

@Serializable
data class SyllabusDto(
    val id: String = "",
    val title: String = "",
    @SerialName("modules_summary") val modulesSummary: String = "",
    val modules: List<SyllabusModuleDto> = emptyList()
)

@Serializable
data class SubjectDto(
    val id: String,
    val semester: String,
    @SerialName("semester_number") val semesterNumber: Int = 0,
    @SerialName("semester_name") val semesterName: String = "",
    @SerialName("course_id") val courseId: String = "",
    @SerialName("course_name") val courseName: String = "",
    val name: String,
    val code: String,
    val credits: String = "3.0",
    val description: String = "",
    @SerialName("is_elective") val isElective: Boolean = false,
    val syllabus: SyllabusDto? = null,
    val units: List<UnitDto> = emptyList()
)

@Serializable
data class ExamPatternDto(
    val id: String,
    @SerialName("university_name") val universityName: String = "",
    val name: String,
    @SerialName("blueprint_id") val blueprintId: String? = null,
    @SerialName("total_marks") val totalMarks: Int = 100,
    @SerialName("external_marks") val externalMarks: Int = 70,
    @SerialName("internal_marks") val internalMarks: Int = 30,
    @SerialName("duration_minutes") val durationMinutes: Int = 180,
    val description: String = ""
)

@Serializable
data class DocumentDto(
    val id: String,
    val owner: String = "",
    @SerialName("owner_email") val ownerEmail: String = "",
    @SerialName("owner_name") val ownerName: String = "",
    @SerialName("is_owner") val isOwner: Boolean = true,
    @SerialName("original_filename") val originalFilename: String,
    @SerialName("file_size") val fileSize: Long = 0,
    @SerialName("document_category") val documentCategory: String = "notes",
    @SerialName("upload_timestamp") val uploadTimestamp: String = "",
    val subject: String? = null,
    @SerialName("subject_name") val subjectName: String? = null,
    @SerialName("subject_code") val subjectCode: String? = null,
    val description: String = "",
    @SerialName("processing_status") val processingStatus: String = "pending",
    @SerialName("processing_progress") val processingProgress: Int = 0,
    @SerialName("page_count") val pageCount: Int = 0,
    @SerialName("chunk_count") val chunkCount: Int = 0,
    @SerialName("processing_error") val processingError: String = "",
    val visibility: String = "private",
    @SerialName("shared_with_count") val sharedWithCount: Int = 0
)

@Serializable
data class ShareDocumentRequest(val email: String)

@Serializable
data class ConversationDto(
    val id: String,
    val title: String,
    val subject: String? = null,
    @SerialName("subject_name") val subjectName: String? = null,
    @SerialName("subject_code") val subjectCode: String? = null,
    @SerialName("selected_document_ids") val selectedDocumentIds: List<String> = emptyList(),
    @SerialName("message_count") val messageCount: Int = 0,
    @SerialName("last_message_preview") val lastMessagePreview: String = "",
    @SerialName("updated_at") val updatedAt: String = ""
)

@Serializable
data class CreateConversationRequest(
    val title: String = "New Study Session",
    val subject: String? = null,
    @SerialName("selected_document_ids") val selectedDocumentIds: List<String> = emptyList()
)

@Serializable
data class MessageSourceDto(
    val id: String? = null,
    @SerialName("document_id") val documentId: String? = null,
    @SerialName("document_name") val documentName: String = "",
    @SerialName("page_number") val pageNumber: Int = 0,
    @SerialName("chunk_index") val chunkIndex: Int = 0,
    @SerialName("relevance_score") val relevanceScore: Double = 0.0,
    val snippet: String = ""
)

@Serializable
data class ChatMessageDto(
    val id: String,
    val conversation: String = "",
    val sender: String,
    val content: String,
    val mode: String = "normal",
    @SerialName("ai_model") val aiModel: String = "",
    @SerialName("has_sufficient_context") val hasSufficientContext: Boolean = true,
    @SerialName("grounding_status") val groundingStatus: String? = null,
    val sources: List<MessageSourceDto> = emptyList(),
    @SerialName("created_at") val createdAt: String = ""
)

@Serializable
data class SendMessageRequest(
    val content: String,
    val mode: String = "normal",
    @SerialName("document_ids") val documentIds: List<String>? = null
)

@Serializable
data class SendMessageResponse(
    val conversation: ConversationDto? = null,
    @SerialName("user_message") val userMessage: ChatMessageDto,
    @SerialName("assistant_message") val assistantMessage: ChatMessageDto
)

@Serializable
data class UsageAccountDto(
    val id: String = "",
    @SerialName("plan_tier") val planTier: String = "free",
    @SerialName("monthly_credits_limit") val monthlyCreditsLimit: Int = 0,
    @SerialName("credits_used") val creditsUsed: Int = 0,
    @SerialName("credits_reserved") val creditsReserved: Int = 0,
    @SerialName("credits_remaining") val creditsRemaining: Int = 0,
    @SerialName("ocr_pages_limit") val ocrPagesLimit: Int = 0,
    @SerialName("ocr_pages_remaining") val ocrPagesRemaining: Int = 0,
    @SerialName("exports_limit") val exportsLimit: Int = 0,
    @SerialName("exports_remaining") val exportsRemaining: Int = 0
)

@Serializable
data class RenameConversationRequest(val title: String)

@Serializable
data class UsageLedgerEntryDto(
    val id: String = "",
    @SerialName("task_class") val taskClass: String = "",
    @SerialName("provider_slug") val providerSlug: String = "",
    @SerialName("model_id") val modelId: String = "",
    @SerialName("credits_charged") val creditsCharged: Int = 0,
    val status: String = "settled",
    @SerialName("created_at") val createdAt: String = ""
)

@Serializable
data class UsageSummaryDto(
    val account: UsageAccountDto = UsageAccountDto(),
    @SerialName("recent_entries") val recentEntries: List<UsageLedgerEntryDto> = emptyList(),
    @SerialName("routing_label") val routingLabel: String? = null
)

@Serializable
data class QuestionPaperItemDto(
    val id: String,
    @SerialName("section_index") val sectionIndex: Int = 0,
    @SerialName("section_name") val sectionName: String = "",
    @SerialName("section_instructions") val sectionInstructions: String = "",
    @SerialName("question_number") val questionNumber: String = "",
    @SerialName("question_text") val questionText: String = "",
    @SerialName("question_type") val questionType: String = "",
    val marks: Int = 0,
    @SerialName("unit_number") val unitNumber: Int? = null,
    val difficulty: String = "medium",
    val options: List<String> = emptyList(),
    @SerialName("correct_answer") val correctAnswer: String = "",
    @SerialName("marking_rubric") val markingRubric: List<String> = emptyList()
)

@Serializable
data class QuestionPaperDto(
    val id: String,
    val subject: String? = null,
    @SerialName("subject_name") val subjectName: String? = null,
    @SerialName("subject_code") val subjectCode: String? = null,
    val title: String,
    @SerialName("duration_minutes") val durationMinutes: Int = 180,
    @SerialName("maximum_marks") val maximumMarks: Int = 70,
    val difficulty: String = "medium",
    @SerialName("grounding_status") val groundingStatus: String = "",
    @SerialName("ai_model") val aiModel: String = "",
    val items: List<QuestionPaperItemDto> = emptyList(),
    @SerialName("created_at") val createdAt: String = ""
)

@Serializable
data class CreateQuestionPaperRequest(
    val subject: String,
    @SerialName("exam_pattern") val examPattern: String? = null,
    val title: String = "",
    val difficulty: String = "medium",
    @SerialName("source_grounded") val sourceGrounded: Boolean = true
)

@Serializable
data class FlashcardDto(
    val id: String,
    @SerialName("order_index") val orderIndex: Int = 0,
    val front: String,
    val back: String,
    val hint: String = "",
    val difficulty: String = "medium",
    val mastered: Boolean = false
)

@Serializable
data class FlashcardSetDto(
    val id: String,
    val subject: String? = null,
    @SerialName("subject_name") val subjectName: String? = null,
    val title: String,
    val cards: List<FlashcardDto> = emptyList(),
    @SerialName("created_at") val createdAt: String = ""
)

@Serializable
data class CreateFlashcardSetRequest(
    val subject: String,
    val title: String = "",
    val count: Int = 10
)

@Serializable
data class DefinitionDto(
    val term: String = "",
    val definition: String = ""
)

@Serializable
data class GeneratedNoteContentDto(
    val title: String = "",
    @SerialName("unit_title") val unitTitle: String = "",
    @SerialName("important_definitions") val importantDefinitions: List<DefinitionDto> = emptyList(),
    @SerialName("key_formulas_or_algorithms") val keyFormulasOrAlgorithms: List<String> = emptyList(),
    @SerialName("core_concepts") val coreConcepts: List<String> = emptyList(),
    @SerialName("worked_examples") val workedExamples: List<String> = emptyList(),
    @SerialName("exam_tips") val examTips: List<String> = emptyList()
)

@Serializable
data class GeneratedNoteDto(
    val id: String,
    val subject: String? = null,
    @SerialName("subject_name") val subjectName: String? = null,
    val title: String,
    @SerialName("content_json") val contentJson: GeneratedNoteContentDto? = null,
    @SerialName("grounding_status") val groundingStatus: String = "",
    @SerialName("created_at") val createdAt: String = ""
)

@Serializable
data class CreateNoteRequest(
    val subject: String,
    val title: String = "",
    val topic: String = ""
)

@Serializable
data class ExportJobDto(
    val id: String,
    @SerialName("export_type") val exportType: String = "question_paper",
    val title: String = "",
    val status: String = "pending",
    @SerialName("error_message") val errorMessage: String = "",
    @SerialName("created_at") val createdAt: String = ""
)

@Serializable
data class CreateExportRequest(
    @SerialName("export_type") val exportType: String,
    @SerialName("question_paper") val questionPaper: String? = null,
    @SerialName("generated_note") val generatedNote: String? = null
)

@Serializable
data class BillingPlanDto(
    val id: String = "",
    val slug: String = "",
    @SerialName("plan_tier") val planTier: String = "free",
    val name: String = "",
    @SerialName("price_inr") val priceInr: Int = 0,
    @SerialName("monthly_credits") val monthlyCredits: Int = 0,
    @SerialName("ocr_pages_limit") val ocrPagesLimit: Int = 0,
    @SerialName("exports_limit") val exportsLimit: Int = 0
)
