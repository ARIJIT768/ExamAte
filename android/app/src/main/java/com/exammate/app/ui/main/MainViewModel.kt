package com.exammate.app.ui.main

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.OpenableColumns
import androidx.core.content.FileProvider
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.exammate.app.data.local.TokenStore
import com.exammate.app.data.model.*
import com.exammate.app.data.remote.ApiClient
import com.exammate.app.data.remote.extractError
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.File

data class MainUiState(
    val isLoading: Boolean = false,
    val bannerMessage: String? = null,
    val isError: Boolean = false,
    val subjects: List<SubjectDto> = emptyList(),
    val examPatterns: List<ExamPatternDto> = emptyList(),
    val usageSummary: UsageSummaryDto? = null,
    val documents: List<DocumentDto> = emptyList(),
    val sharedDocuments: List<DocumentDto> = emptyList(),
    val conversations: List<ConversationDto> = emptyList(),
    val activeConversation: ConversationDto? = null,
    val messages: List<ChatMessageDto> = emptyList(),
    val isSendingMessage: Boolean = false,
    val questionPapers: List<QuestionPaperDto> = emptyList(),
    val activePaper: QuestionPaperDto? = null,
    val generatedNotes: List<GeneratedNoteDto> = emptyList(),
    val activeNote: GeneratedNoteDto? = null,
    val flashcardSets: List<FlashcardSetDto> = emptyList(),
    val exports: List<ExportJobDto> = emptyList(),
    val plans: List<BillingPlanDto> = emptyList(),
    val isGenerating: Boolean = false,
    val isUploading: Boolean = false,
    val readerFile: File? = null,
    val readerTitle: String = "",
    val readerDocument: DocumentDto? = null,
    val readerInitialPage: Int = 1
)

class MainViewModel(
    private val tokenStore: TokenStore,
    private val apiClient: ApiClient
) : ViewModel() {

    private val _state = MutableStateFlow(MainUiState())
    val state: StateFlow<MainUiState> = _state.asStateFlow()

    fun loadInitialData(user: UserDto?) {
        viewModelScope.launch {
            _state.update { it.copy(isLoading = true) }
            try {
                val semesterId = user?.profile?.currentSemester
                val universityId = user?.profile?.university
                val subjRes = apiClient.api().getSubjects(semesterId = semesterId)
                val patRes = apiClient.api().getExamPatterns(universityId = universityId)
                val usageRes = apiClient.api().getUsageSummary()
                val docsRes = apiClient.api().getDocuments(ownership = "owned")
                val sharedRes = apiClient.api().getSharedDocuments()
                val convRes = apiClient.api().getConversations()
                val paperRes = apiClient.api().getQuestionPapers()
                val notesRes = apiClient.api().getNotes()
                val flashRes = apiClient.api().getFlashcardSets()
                val expRes = apiClient.api().getExports()
                val planRes = apiClient.api().getPlans()

                _state.update {
                    it.copy(
                        isLoading = false,
                        subjects = subjRes.body()?.results.orEmpty(),
                        examPatterns = patRes.body()?.results.orEmpty(),
                        usageSummary = usageRes.body(),
                        documents = docsRes.body()?.results.orEmpty(),
                        sharedDocuments = sharedRes.body()?.results.orEmpty(),
                        conversations = convRes.body()?.results.orEmpty(),
                        questionPapers = paperRes.body()?.results.orEmpty(),
                        generatedNotes = notesRes.body()?.results.orEmpty(),
                        flashcardSets = flashRes.body()?.results.orEmpty(),
                        exports = expRes.body()?.results.orEmpty(),
                        plans = planRes.body()?.results.orEmpty()
                    )
                }
            } catch (e: Exception) {
                _state.update {
                    it.copy(isLoading = false, bannerMessage = e.localizedMessage ?: "Failed to load data", isError = true)
                }
            }
        }
    }

    fun refreshUsage() {
        viewModelScope.launch {
            try {
                val res = apiClient.api().getUsageSummary()
                if (res.isSuccessful) _state.update { it.copy(usageSummary = res.body()) }
            } catch (_: Exception) {}
        }
    }

    fun refreshDocuments() {
        viewModelScope.launch {
            try {
                val docsRes = apiClient.api().getDocuments(ownership = "owned")
                val sharedRes = apiClient.api().getSharedDocuments()
                _state.update {
                    it.copy(
                        documents = docsRes.body()?.results ?: it.documents,
                        sharedDocuments = sharedRes.body()?.results ?: it.sharedDocuments
                    )
                }
            } catch (_: Exception) {}
        }
    }

    fun uploadPdf(
        context: Context,
        uri: Uri,
        category: String,
        subjectId: String?,
        description: String
    ) {
        viewModelScope.launch {
            _state.update { it.copy(isUploading = true) }
            try {
                val (fileName, bytes) = withContext(Dispatchers.IO) {
                    val name = queryFileName(context, uri) ?: "document.pdf"
                    val data = context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
                        ?: throw IllegalStateException("Cannot read selected file")
                    name to data
                }
                val fileBody = bytes.toRequestBody("application/pdf".toMediaType())
                val filePart = MultipartBody.Part.createFormData("file", fileName, fileBody)
                val catBody = category.toRequestBody("text/plain".toMediaType())
                val subjBody = subjectId?.toRequestBody("text/plain".toMediaType())
                val descBody = description.toRequestBody("text/plain".toMediaType())
                val rightsBody = "true".toRequestBody("text/plain".toMediaType())

                val res = apiClient.api().uploadDocument(filePart, catBody, subjBody, descBody, rightsBody)
                if (res.isSuccessful) {
                    _state.update {
                        it.copy(isUploading = false, bannerMessage = "Uploaded $fileName for indexing", isError = false)
                    }
                    refreshDocuments()
                } else {
                    _state.update {
                        it.copy(isUploading = false, bannerMessage = res.extractError("Upload failed"), isError = true)
                    }
                }
            } catch (e: Exception) {
                _state.update {
                    it.copy(isUploading = false, bannerMessage = e.localizedMessage ?: "Upload failed", isError = true)
                }
            }
        }
    }

    fun reprocessDocument(docId: String) {
        viewModelScope.launch {
            try {
                val res = apiClient.api().reprocessDocument(docId)
                if (res.isSuccessful) {
                    _state.update { it.copy(bannerMessage = "Reprocessing queued", isError = false) }
                    refreshDocuments()
                } else {
                    _state.update { it.copy(bannerMessage = res.extractError("Reprocess failed"), isError = true) }
                }
            } catch (e: Exception) {
                _state.update { it.copy(bannerMessage = e.localizedMessage, isError = true) }
            }
        }
    }

    fun deleteDocument(docId: String) {
        viewModelScope.launch {
            try {
                val res = apiClient.api().deleteDocument(docId)
                if (res.isSuccessful) {
                    _state.update {
                        it.copy(
                            documents = it.documents.filterNot { d -> d.id == docId },
                            bannerMessage = "Document deleted",
                            isError = false
                        )
                    }
                } else {
                    _state.update { it.copy(bannerMessage = res.extractError("Delete failed"), isError = true) }
                }
            } catch (e: Exception) {
                _state.update { it.copy(bannerMessage = e.localizedMessage, isError = true) }
            }
        }
    }

    fun shareDocument(docId: String, email: String) {
        viewModelScope.launch {
            try {
                val res = apiClient.api().shareDocument(docId, ShareDocumentRequest(email.trim()))
                if (res.isSuccessful) {
                    _state.update { it.copy(bannerMessage = "Shared with $email", isError = false) }
                    refreshDocuments()
                } else {
                    _state.update { it.copy(bannerMessage = res.extractError("Share failed"), isError = true) }
                }
            } catch (e: Exception) {
                _state.update { it.copy(bannerMessage = e.localizedMessage, isError = true) }
            }
        }
    }

    fun openDocumentPdf(context: Context, doc: DocumentDto, initialPage: Int = 1) {
        viewModelScope.launch {
            try {
                val res = apiClient.api().downloadDocument(doc.id)
                if (res.isSuccessful && res.body() != null) {
                    val file = withContext(Dispatchers.IO) {
                        val dir = File(context.cacheDir, "pdfs").apply { mkdirs() }
                        val target = File(dir, doc.originalFilename.ifBlank { "${doc.id}.pdf" })
                        res.body()!!.byteStream().use { input ->
                            target.outputStream().use { output -> input.copyTo(output) }
                        }
                        target
                    }
                    _state.update {
                        it.copy(
                            readerFile = file,
                            readerTitle = doc.originalFilename,
                            readerDocument = doc,
                            readerInitialPage = initialPage
                        )
                    }
                } else {
                    _state.update { it.copy(bannerMessage = "Could not open PDF", isError = true) }
                }
            } catch (e: Exception) {
                _state.update { it.copy(bannerMessage = e.localizedMessage ?: "Download failed", isError = true) }
            }
        }
    }

    fun closeDocumentReader() {
        _state.update { it.copy(readerFile = null, readerTitle = "", readerDocument = null, readerInitialPage = 1) }
    }

    // Conversations & Chat
    fun createConversation(title: String, subjectId: String?, docIds: List<String>) {
        viewModelScope.launch {
            try {
                val res = apiClient.api().createConversation(
                    CreateConversationRequest(
                        title = title.ifBlank { "Study Session" },
                        subject = subjectId,
                        selectedDocumentIds = docIds
                    )
                )
                if (res.isSuccessful && res.body() != null) {
                    val conv = res.body()!!
                    _state.update {
                        it.copy(
                            conversations = listOf(conv) + it.conversations,
                            activeConversation = conv,
                            messages = emptyList()
                        )
                    }
                } else {
                    _state.update { it.copy(bannerMessage = res.extractError("Could not start chat"), isError = true) }
                }
            } catch (e: Exception) {
                _state.update { it.copy(bannerMessage = e.localizedMessage, isError = true) }
            }
        }
    }

    fun openConversation(conv: ConversationDto) {
        viewModelScope.launch {
            _state.update { it.copy(activeConversation = conv, messages = emptyList()) }
            try {
                val res = apiClient.api().getMessages(conv.id)
                if (res.isSuccessful) {
                    _state.update { it.copy(messages = res.body().orEmpty()) }
                }
            } catch (_: Exception) {}
        }
    }

    fun closeConversation() {
        _state.update { it.copy(activeConversation = null, messages = emptyList()) }
    }

    fun renameConversation(convId: String, newTitle: String) {
        viewModelScope.launch {
            try {
                val res = apiClient.api().renameConversation(convId, RenameConversationRequest(newTitle.trim()))
                if (res.isSuccessful && res.body() != null) {
                    val updated = res.body()!!
                    _state.update { s ->
                        s.copy(
                            conversations = s.conversations.map { if (it.id == convId) updated else it },
                            activeConversation = if (s.activeConversation?.id == convId) updated else s.activeConversation,
                            bannerMessage = "Renamed conversation",
                            isError = false
                        )
                    }
                }
            } catch (_: Exception) {}
        }
    }

    fun deleteConversation(convId: String) {
        viewModelScope.launch {
            try {
                val res = apiClient.api().deleteConversation(convId)
                if (res.isSuccessful) {
                    _state.update { s ->
                        s.copy(
                            conversations = s.conversations.filterNot { it.id == convId },
                            activeConversation = if (s.activeConversation?.id == convId) null else s.activeConversation,
                            bannerMessage = "Conversation deleted",
                            isError = false
                        )
                    }
                }
            } catch (_: Exception) {}
        }
    }

    fun sendMessage(content: String, mode: String) {
        val conv = _state.value.activeConversation ?: return
        viewModelScope.launch {
            _state.update { it.copy(isSendingMessage = true) }
            try {
                val res = apiClient.api().sendMessage(
                    conv.id,
                    SendMessageRequest(
                        content = content.trim(),
                        mode = mode,
                        documentIds = conv.selectedDocumentIds.takeIf { it.isNotEmpty() }
                    )
                )
                if (res.isSuccessful && res.body() != null) {
                    val body = res.body()!!
                    _state.update { s ->
                        val updatedConvs = body.conversation?.let { updated ->
                            s.conversations.map { if (it.id == updated.id) updated else it }
                        } ?: s.conversations
                        s.copy(
                            isSendingMessage = false,
                            conversations = updatedConvs,
                            activeConversation = body.conversation ?: s.activeConversation,
                            messages = s.messages + listOf(body.userMessage, body.assistantMessage)
                        )
                    }
                    refreshUsage()
                } else {
                    _state.update {
                        it.copy(isSendingMessage = false, bannerMessage = res.extractError("AI request failed"), isError = true)
                    }
                }
            } catch (e: Exception) {
                _state.update {
                    it.copy(isSendingMessage = false, bannerMessage = e.localizedMessage ?: "Network error", isError = true)
                }
            }
        }
    }

    // Generators & Exports
    fun generateMockPaper(subjectId: String, patternId: String?, difficulty: String, title: String) {
        viewModelScope.launch {
            _state.update { it.copy(isGenerating = true) }
            try {
                val res = apiClient.api().createQuestionPaper(
                    CreateQuestionPaperRequest(
                        subject = subjectId,
                        examPattern = patternId,
                        title = title.trim(),
                        difficulty = difficulty,
                        sourceGrounded = true
                    )
                )
                if (res.isSuccessful && res.body() != null) {
                    val paper = res.body()!!
                    _state.update {
                        it.copy(
                            isGenerating = false,
                            questionPapers = listOf(paper) + it.questionPapers,
                            activePaper = paper,
                            bannerMessage = "Mock paper generated",
                            isError = false
                        )
                    }
                    refreshUsage()
                } else {
                    _state.update {
                        it.copy(isGenerating = false, bannerMessage = res.extractError("Paper generation failed"), isError = true)
                    }
                }
            } catch (e: Exception) {
                _state.update {
                    it.copy(isGenerating = false, bannerMessage = e.localizedMessage ?: "Generation failed", isError = true)
                }
            }
        }
    }

    fun selectPaper(paper: QuestionPaperDto?) {
        _state.update { it.copy(activePaper = paper) }
    }

    fun generateNote(subjectId: String, title: String, topic: String) {
        viewModelScope.launch {
            _state.update { it.copy(isGenerating = true) }
            try {
                val res = apiClient.api().createNote(
                    CreateNoteRequest(subject = subjectId, title = title.trim(), topic = topic.trim())
                )
                if (res.isSuccessful && res.body() != null) {
                    val note = res.body()!!
                    _state.update {
                        it.copy(
                            isGenerating = false,
                            generatedNotes = listOf(note) + it.generatedNotes,
                            activeNote = note,
                            bannerMessage = "Unit notes generated",
                            isError = false
                        )
                    }
                    refreshUsage()
                } else {
                    _state.update {
                        it.copy(isGenerating = false, bannerMessage = res.extractError("Notes generation failed"), isError = true)
                    }
                }
            } catch (e: Exception) {
                _state.update {
                    it.copy(isGenerating = false, bannerMessage = e.localizedMessage, isError = true)
                }
            }
        }
    }

    fun selectNote(note: GeneratedNoteDto?) {
        _state.update { it.copy(activeNote = note) }
    }

    fun generateFlashcards(subjectId: String, title: String) {
        viewModelScope.launch {
            _state.update { it.copy(isGenerating = true) }
            try {
                val res = apiClient.api().createFlashcardSet(
                    CreateFlashcardSetRequest(subject = subjectId, title = title.trim(), count = 10)
                )
                if (res.isSuccessful && res.body() != null) {
                    val set = res.body()!!
                    _state.update {
                        it.copy(
                            isGenerating = false,
                            flashcardSets = listOf(set) + it.flashcardSets,
                            bannerMessage = "Flashcard set created",
                            isError = false
                        )
                    }
                    refreshUsage()
                } else {
                    _state.update {
                        it.copy(isGenerating = false, bannerMessage = res.extractError("Flashcard generation failed"), isError = true)
                    }
                }
            } catch (e: Exception) {
                _state.update {
                    it.copy(isGenerating = false, bannerMessage = e.localizedMessage, isError = true)
                }
            }
        }
    }

    fun toggleCardMastered(setId: String, cardId: String) {
        viewModelScope.launch {
            try {
                val res = apiClient.api().toggleFlashcardMastered(cardId)
                if (res.isSuccessful && res.body() != null) {
                    val updated = res.body()!!
                    _state.update { state ->
                        state.copy(
                            flashcardSets = state.flashcardSets.map { set ->
                                if (set.id == setId) {
                                    set.copy(cards = set.cards.map { c -> if (c.id == cardId) updated else c })
                                } else set
                            }
                        )
                    }
                }
            } catch (_: Exception) {}
        }
    }

    fun exportQuestionPaperPdf(paperId: String) {
        viewModelScope.launch {
            try {
                val res = apiClient.api().createExport(
                    CreateExportRequest(exportType = "question_paper", questionPaper = paperId)
                )
                if (res.isSuccessful && res.body() != null) {
                    val job = res.body()!!
                    _state.update {
                        it.copy(
                            exports = listOf(job) + it.exports,
                            bannerMessage = "PDF export queued (${job.status})",
                            isError = false
                        )
                    }
                    refreshUsage()
                } else {
                    _state.update { it.copy(bannerMessage = res.extractError("Export failed"), isError = true) }
                }
            } catch (e: Exception) {
                _state.update { it.copy(bannerMessage = e.localizedMessage, isError = true) }
            }
        }
    }

    fun refreshExports() {
        viewModelScope.launch {
            try {
                val res = apiClient.api().getExports()
                if (res.isSuccessful) {
                    _state.update { it.copy(exports = res.body()?.results ?: it.exports) }
                }
            } catch (_: Exception) {}
        }
    }

    fun openExportPdf(context: Context, job: ExportJobDto) {
        viewModelScope.launch {
            try {
                val res = apiClient.api().downloadExport(job.id)
                if (res.isSuccessful && res.body() != null) {
                    val file = withContext(Dispatchers.IO) {
                        val dir = File(context.filesDir, "exports").apply { mkdirs() }
                        val target = File(dir, "exammate_${job.id}.pdf")
                        res.body()!!.byteStream().use { input ->
                            target.outputStream().use { output -> input.copyTo(output) }
                        }
                        target
                    }
                    launchPdfViewer(context, file)
                } else {
                    _state.update { it.copy(bannerMessage = "Export PDF not ready yet", isError = true) }
                }
            } catch (e: Exception) {
                _state.update { it.copy(bannerMessage = e.localizedMessage, isError = true) }
            }
        }
    }

    fun clearBanner() {
        _state.update { it.copy(bannerMessage = null, isError = false) }
    }

    private fun launchPdfViewer(context: Context, file: File) {
        val uri = FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", file)
        val intent = Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(uri, "application/pdf")
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
        context.startActivity(Intent.createChooser(intent, "Open PDF"))
    }

    private fun queryFileName(context: Context, uri: Uri): String? {
        context.contentResolver.query(uri, null, null, null, null)?.use { cursor ->
            val idx = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
            if (idx >= 0 && cursor.moveToFirst()) {
                return cursor.getString(idx)
            }
        }
        return null
    }
}
