package com.exammate.app.data.remote

import com.exammate.app.data.model.*
import okhttp3.MultipartBody
import okhttp3.RequestBody
import okhttp3.ResponseBody
import retrofit2.Response
import retrofit2.http.*

interface ExamMateApi {
    // Health
    @GET("health/")
    suspend fun health(): Response<Map<String, String>>

    // Auth
    @POST("auth/login/")
    suspend fun login(@Body body: LoginRequest): Response<AuthResponse>

    @POST("auth/register/")
    suspend fun register(@Body body: RegisterRequest): Response<AuthResponse>

    @POST("auth/refresh/")
    suspend fun refresh(@Body body: RefreshRequest): Response<RefreshResponse>

    @POST("auth/logout/")
    suspend fun logout(@Body body: LogoutRequest): Response<Unit>

    @GET("auth/profile/")
    suspend fun getProfile(): Response<UserDto>

    @PATCH("auth/profile/")
    suspend fun updateProfile(@Body body: UpdateProfileRequest): Response<UserDto>

    @POST("auth/account/")
    suspend fun deleteAccount(@Body body: DeleteAccountRequest): Response<Unit>

    // Academics
    @GET("academics/universities/")
    suspend fun getUniversities(): Response<PaginatedResponse<UniversityDto>>

    @GET("academics/courses/")
    suspend fun getCourses(@Query("university") universityId: String? = null): Response<PaginatedResponse<CourseDto>>

    @GET("academics/semesters/")
    suspend fun getSemesters(@Query("course") courseId: String? = null): Response<PaginatedResponse<SemesterDto>>

    @GET("academics/subjects/")
    suspend fun getSubjects(
        @Query("semester") semesterId: String? = null,
        @Query("course") courseId: String? = null,
        @Query("search") search: String? = null
    ): Response<PaginatedResponse<SubjectDto>>

    @GET("academics/exam-patterns/")
    suspend fun getExamPatterns(@Query("university") universityId: String? = null): Response<PaginatedResponse<ExamPatternDto>>

    // Documents
    @GET("documents/")
    suspend fun getDocuments(
        @Query("ownership") ownership: String? = null,
        @Query("subject") subjectId: String? = null,
        @Query("search") search: String? = null
    ): Response<PaginatedResponse<DocumentDto>>

    @GET("documents/shared/")
    suspend fun getSharedDocuments(): Response<PaginatedResponse<DocumentDto>>

    @Multipart
    @POST("documents/")
    suspend fun uploadDocument(
        @Part file: MultipartBody.Part,
        @Part("document_category") category: RequestBody,
        @Part("subject") subject: RequestBody?,
        @Part("description") description: RequestBody,
        @Part("rights_attested") rightsAttested: RequestBody
    ): Response<DocumentDto>

    @DELETE("documents/{id}/")
    suspend fun deleteDocument(@Path("id") id: String): Response<Unit>

    @POST("documents/{id}/reprocess/")
    suspend fun reprocessDocument(@Path("id") id: String): Response<Unit>

    @POST("documents/{id}/share/")
    suspend fun shareDocument(@Path("id") id: String, @Body body: ShareDocumentRequest): Response<Unit>

    @Streaming
    @GET("documents/{id}/download/")
    suspend fun downloadDocument(@Path("id") id: String): Response<ResponseBody>

    // Chat
    @GET("chat/conversations/")
    suspend fun getConversations(@Query("subject") subjectId: String? = null): Response<PaginatedResponse<ConversationDto>>

    @POST("chat/conversations/")
    suspend fun createConversation(@Body body: CreateConversationRequest): Response<ConversationDto>

    @PATCH("chat/conversations/{id}/")
    suspend fun renameConversation(@Path("id") id: String, @Body body: RenameConversationRequest): Response<ConversationDto>

    @DELETE("chat/conversations/{id}/")
    suspend fun deleteConversation(@Path("id") id: String): Response<Unit>

    @GET("chat/conversations/{id}/messages/")
    suspend fun getMessages(@Path("id") conversationId: String): Response<List<ChatMessageDto>>

    @POST("chat/conversations/{id}/messages/")
    suspend fun sendMessage(
        @Path("id") conversationId: String,
        @Body body: SendMessageRequest
    ): Response<SendMessageResponse>

    // Gateway / Usage
    @GET("gateway/usage/")
    suspend fun getUsageSummary(): Response<UsageSummaryDto>

    // Generators
    @GET("generators/question-papers/")
    suspend fun getQuestionPapers(): Response<PaginatedResponse<QuestionPaperDto>>

    @POST("generators/question-papers/")
    suspend fun createQuestionPaper(@Body body: CreateQuestionPaperRequest): Response<QuestionPaperDto>

    @GET("generators/notes/")
    suspend fun getNotes(): Response<PaginatedResponse<GeneratedNoteDto>>

    @POST("generators/notes/")
    suspend fun createNote(@Body body: CreateNoteRequest): Response<GeneratedNoteDto>

    @GET("generators/flashcards/")
    suspend fun getFlashcardSets(): Response<PaginatedResponse<FlashcardSetDto>>

    @POST("generators/flashcards/")
    suspend fun createFlashcardSet(@Body body: CreateFlashcardSetRequest): Response<FlashcardSetDto>

    @POST("generators/flashcards/cards/{id}/mastered/")
    suspend fun toggleFlashcardMastered(@Path("id") cardId: String): Response<FlashcardDto>

    // Exports
    @GET("exports/")
    suspend fun getExports(): Response<PaginatedResponse<ExportJobDto>>

    @POST("exports/")
    suspend fun createExport(@Body body: CreateExportRequest): Response<ExportJobDto>

    @Streaming
    @GET("exports/{id}/download/")
    suspend fun downloadExport(@Path("id") id: String): Response<ResponseBody>

    // Billing
    @GET("billing/plans/")
    suspend fun getPlans(): Response<PaginatedResponse<BillingPlanDto>>
}
