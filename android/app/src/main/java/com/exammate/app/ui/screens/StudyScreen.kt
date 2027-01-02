package com.exammate.app.ui.screens

import androidx.compose.animation.core.*
import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.exammate.app.data.model.ChatMessageDto
import com.exammate.app.data.model.ConversationDto
import com.exammate.app.data.model.MessageSourceDto
import com.exammate.app.ui.components.*
import com.exammate.app.ui.main.MainUiState

private val EXAM_MODES = listOf(
    "normal" to "Standard Q&A",
    "exam_10" to "10-Mark Answer",
    "short_5" to "5-Mark Note",
    "short_2" to "2-Mark Brief",
    "summary" to "Summary",
    "mcq" to "MCQs",
    "revision_notes" to "Revision Notes",
    "practice" to "Practice Questions",
    "evaluate" to "Evaluate Answer"
)

private val STARTER_PROMPTS = listOf(
    "Explain the key concepts from my uploaded notes",
    "Give me 5 important 2-mark exam questions",
    "Summarize the main formulas for quick revision"
)

@Composable
fun StudyScreen(
    state: MainUiState,
    onCreateConversation: (title: String, subjectId: String?, docIds: List<String>) -> Unit,
    onOpenConversation: (ConversationDto) -> Unit,
    onCloseConversation: () -> Unit,
    onRenameConversation: (String, String) -> Unit,
    onDeleteConversation: (String) -> Unit,
    onSendMessage: (content: String, mode: String) -> Unit
) {
    val active = state.activeConversation
    if (active == null) {
        ConversationListView(
            state = state,
            onCreateConversation = onCreateConversation,
            onOpenConversation = onOpenConversation,
            onRenameConversation = onRenameConversation,
            onDeleteConversation = onDeleteConversation
        )
    } else {
        ChatSessionView(
            conversation = active,
            messages = state.messages,
            isSending = state.isSendingMessage,
            onBack = onCloseConversation,
            onSend = onSendMessage
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun ConversationListView(
    state: MainUiState,
    onCreateConversation: (String, String?, List<String>) -> Unit,
    onOpenConversation: (ConversationDto) -> Unit,
    onRenameConversation: (String, String) -> Unit,
    onDeleteConversation: (String) -> Unit
) {
    var showNewDialog by remember { mutableStateOf(false) }
    var renameTarget by remember { mutableStateOf<ConversationDto?>(null) }
    var deleteTarget by remember { mutableStateOf<ConversationDto?>(null) }

    Scaffold(
        floatingActionButton = {
            FloatingActionButton(
                onClick = { showNewDialog = true },
                containerColor = MaterialTheme.colorScheme.primary,
                contentColor = MaterialTheme.colorScheme.onPrimary,
                shape = CircleShape
            ) {
                Icon(Icons.Default.Edit, contentDescription = "New Chat")
            }
        }
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .background(MaterialTheme.colorScheme.background),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            item {
                Text("Chats", style = MaterialTheme.typography.headlineMedium)
                Spacer(Modifier.height(2.dp))
                Text(
                    "Your study conversations grounded in course PDFs",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Spacer(Modifier.height(6.dp))
            }

            if (state.conversations.isEmpty()) {
                item {
                    EmptyStateView(
                        icon = Icons.Default.ChatBubbleOutline,
                        title = "Start your first study chat",
                        subtitle = "Ask questions from your notes, generate exam answers, or test yourself.",
                        actionLabel = "New Chat",
                        onAction = { showNewDialog = true }
                    )
                }
            } else {
                items(state.conversations, key = { it.id }) { conv ->
                    ExamCard(onClick = { onOpenConversation(conv) }, contentPadding = 14.dp) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Column(modifier = Modifier.weight(1f)) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    Text(
                                        conv.title,
                                        style = MaterialTheme.typography.titleMedium,
                                        modifier = Modifier.weight(1f, fill = false),
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis
                                    )
                                    if (!conv.subjectCode.isNullOrBlank()) {
                                        StatusBadge(conv.subjectCode)
                                    }
                                }
                                if (conv.lastMessagePreview.isNotBlank()) {
                                    Spacer(Modifier.height(4.dp))
                                    Text(
                                        stripMarkdown(conv.lastMessagePreview),
                                        style = MaterialTheme.typography.bodyMedium,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis
                                    )
                                }
                            }
                            IconButton(onClick = { renameTarget = conv }) {
                                Icon(
                                    Icons.Default.Edit,
                                    contentDescription = "Rename",
                                    modifier = Modifier.size(18.dp),
                                    tint = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                            IconButton(onClick = { deleteTarget = conv }) {
                                Icon(
                                    Icons.Default.DeleteOutline,
                                    contentDescription = "Delete",
                                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                                    modifier = Modifier.size(18.dp)
                                )
                            }
                        }
                    }
                }
            }
        }
    }

    if (showNewDialog) {
        var title by remember { mutableStateOf("") }
        var selectedSubjectId by remember { mutableStateOf(state.subjects.firstOrNull()?.id) }
        var subjectMenuExpanded by remember { mutableStateOf(false) }
        val selectedDocIds = remember { mutableStateListOf<String>() }

        AlertDialog(
            onDismissRequest = { showNewDialog = false },
            title = { Text("New Study Chat") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    OutlinedTextField(
                        value = title,
                        onValueChange = { title = it },
                        label = { Text("Topic or Title") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    if (state.subjects.isNotEmpty()) {
                        val selectedSubject = state.subjects.find { it.id == selectedSubjectId }
                        ExposedDropdownMenuBox(
                            expanded = subjectMenuExpanded,
                            onExpandedChange = { subjectMenuExpanded = !subjectMenuExpanded }
                        ) {
                            OutlinedTextField(
                                value = selectedSubject?.name ?: "All Subjects",
                                onValueChange = {},
                                readOnly = true,
                                label = { Text("Subject") },
                                trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = subjectMenuExpanded) },
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .menuAnchor(MenuAnchorType.PrimaryNotEditable)
                            )
                            ExposedDropdownMenu(
                                expanded = subjectMenuExpanded,
                                onDismissRequest = { subjectMenuExpanded = false }
                            ) {
                                state.subjects.forEach { subj ->
                                    DropdownMenuItem(
                                        text = { Text(subj.name) },
                                        onClick = {
                                            selectedSubjectId = subj.id
                                            subjectMenuExpanded = false
                                        }
                                    )
                                }
                            }
                        }
                    }
                    val readyDocs = state.documents.filter { it.processingStatus == "completed" }
                    if (readyDocs.isNotEmpty()) {
                        Text("Attach PDFs (optional):", style = MaterialTheme.typography.labelMedium)
                        Row(
                            modifier = Modifier.horizontalScroll(rememberScrollState()),
                            horizontalArrangement = Arrangement.spacedBy(6.dp)
                        ) {
                            readyDocs.forEach { doc ->
                                val picked = doc.id in selectedDocIds
                                FilterChip(
                                    selected = picked,
                                    onClick = {
                                        if (picked) selectedDocIds.remove(doc.id) else selectedDocIds.add(doc.id)
                                    },
                                    label = {
                                        Text(doc.originalFilename, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                    }
                                )
                            }
                        }
                    }
                }
            },
            confirmButton = {
                Button(onClick = {
                    onCreateConversation(title, selectedSubjectId, selectedDocIds.toList())
                    showNewDialog = false
                }) { Text("Start") }
            },
            dismissButton = {
                TextButton(onClick = { showNewDialog = false }) { Text("Cancel") }
            }
        )
    }

    if (renameTarget != null) {
        var draft by remember(renameTarget) { mutableStateOf(renameTarget!!.title) }
        AlertDialog(
            onDismissRequest = { renameTarget = null },
            title = { Text("Rename Chat") },
            text = {
                OutlinedTextField(
                    value = draft,
                    onValueChange = { draft = it },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )
            },
            confirmButton = {
                Button(enabled = draft.isNotBlank(), onClick = {
                    onRenameConversation(renameTarget!!.id, draft)
                    renameTarget = null
                }) { Text("Save") }
            },
            dismissButton = {
                TextButton(onClick = { renameTarget = null }) { Text("Cancel") }
            }
        )
    }

    if (deleteTarget != null) {
        ConfirmActionDialog(
            title = "Delete Chat?",
            message = "Delete \"${deleteTarget!!.title}\" and its messages?",
            onConfirm = {
                onDeleteConversation(deleteTarget!!.id)
                deleteTarget = null
            },
            onDismiss = { deleteTarget = null }
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun ChatSessionView(
    conversation: ConversationDto,
    messages: List<ChatMessageDto>,
    isSending: Boolean,
    onBack: () -> Unit,
    onSend: (String, String) -> Unit
) {
    var input by remember { mutableStateOf("") }
    var selectedMode by remember { mutableStateOf("normal") }
    var modeMenuOpen by remember { mutableStateOf(false) }
    var citationsToShow by remember { mutableStateOf<List<MessageSourceDto>?>(null) }
    val listState = rememberLazyListState()
    val clipboard = LocalClipboardManager.current

    LaunchedEffect(messages.size, isSending) {
        if (messages.isNotEmpty()) {
            listState.animateScrollToItem(messages.size - 1)
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
    ) {
        // Minimal Claude/ChatGPT-style Top Bar
        TopAppBar(
            windowInsets = WindowInsets(0),
            colors = TopAppBarDefaults.topAppBarColors(
                containerColor = MaterialTheme.colorScheme.background
            ),
            title = {
                Column {
                    Text(
                        conversation.title,
                        style = MaterialTheme.typography.titleMedium,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                    if (!conversation.subjectName.isNullOrBlank()) {
                        Text(
                            conversation.subjectName,
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            },
            navigationIcon = {
                IconButton(onClick = onBack) {
                    Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                }
            }
        )

        // Messages List
        LazyColumn(
            state = listState,
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth(),
            contentPadding = PaddingValues(horizontal = 16.dp, vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(18.dp)
        ) {
            if (messages.isEmpty()) {
                item {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(top = 48.dp, bottom = 16.dp),
                        horizontalAlignment = Alignment.CenterHorizontally
                    ) {
                        Text(
                            "What are we studying today?",
                            style = MaterialTheme.typography.headlineMedium
                        )
                        Spacer(Modifier.height(6.dp))
                        Text(
                            "Ask a question from your syllabus or notes",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        Spacer(Modifier.height(24.dp))
                        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            STARTER_PROMPTS.forEach { prompt ->
                                ExamCard(
                                    onClick = { if (!isSending) onSend(prompt, selectedMode) },
                                    contentPadding = 14.dp
                                ) {
                                    Text(prompt, style = MaterialTheme.typography.bodyMedium)
                                }
                            }
                        }
                    }
                }
            } else {
                items(messages, key = { it.id }) { msg ->
                    val isUser = msg.sender == "user"
                    if (isUser) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.End
                        ) {
                            Surface(
                                shape = RoundedCornerShape(20.dp),
                                color = MaterialTheme.colorScheme.surfaceVariant,
                                modifier = Modifier.widthIn(max = 300.dp)
                            ) {
                                Text(
                                    msg.content,
                                    color = MaterialTheme.colorScheme.onSurface,
                                    style = MaterialTheme.typography.bodyLarge,
                                    modifier = Modifier.padding(horizontal = 16.dp, vertical = 11.dp)
                                )
                            }
                        }
                    } else {
                        // Clean full-width editorial assistant response (Claude/ChatGPT style)
                        Column(modifier = Modifier.fillMaxWidth()) {
                            MarkdownText(
                                markdown = msg.content,
                                color = MaterialTheme.colorScheme.onSurface
                            )
                            Spacer(Modifier.height(8.dp))
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(12.dp)
                            ) {
                                IconButton(
                                    onClick = { clipboard.setText(AnnotatedString(msg.content)) },
                                    modifier = Modifier.size(28.dp)
                                ) {
                                    Icon(
                                        Icons.Default.ContentCopy,
                                        contentDescription = "Copy",
                                        modifier = Modifier.size(16.dp),
                                        tint = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }
                                if (msg.sources.isNotEmpty()) {
                                    TextButton(
                                        onClick = { citationsToShow = msg.sources },
                                        contentPadding = PaddingValues(horizontal = 8.dp, vertical = 2.dp),
                                        modifier = Modifier.height(28.dp)
                                    ) {
                                        Icon(
                                            Icons.Default.Description,
                                            contentDescription = null,
                                            modifier = Modifier.size(14.dp)
                                        )
                                        Spacer(Modifier.width(4.dp))
                                        Text(
                                            "${msg.sources.size} sources",
                                            style = MaterialTheme.typography.labelMedium
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
                if (isSending) {
                    item { TypingIndicatorBubble() }
                }
            }
        }

        // Clean Claude/ChatGPT-style Composer
        Surface(
            color = MaterialTheme.colorScheme.surface,
            tonalElevation = 2.dp,
            shape = RoundedCornerShape(topStart = 20.dp, topEnd = 20.dp)
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 14.dp, vertical = 10.dp)
            ) {
                OutlinedTextField(
                    value = input,
                    onValueChange = { input = it },
                    placeholder = { Text("Ask ExamMate...") },
                    maxLines = 5,
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedBorderColor = MaterialTheme.colorScheme.outline,
                        unfocusedBorderColor = MaterialTheme.colorScheme.outline
                    ),
                    shape = RoundedCornerShape(18.dp),
                    modifier = Modifier.fillMaxWidth()
                )
                Spacer(Modifier.height(8.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Box {
                        val modeLabel = EXAM_MODES.find { it.first == selectedMode }?.second ?: "Standard Q&A"
                        TextButton(
                            onClick = { modeMenuOpen = true },
                            contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp)
                        ) {
                            Icon(Icons.Default.Tune, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text(modeLabel, style = MaterialTheme.typography.labelMedium)
                            Icon(Icons.Default.ArrowDropDown, contentDescription = null, modifier = Modifier.size(16.dp))
                        }
                        DropdownMenu(
                            expanded = modeMenuOpen,
                            onDismissRequest = { modeMenuOpen = false }
                        ) {
                            EXAM_MODES.forEach { (key, label) ->
                                DropdownMenuItem(
                                    text = { Text(label) },
                                    onClick = {
                                        selectedMode = key
                                        modeMenuOpen = false
                                    }
                                )
                            }
                        }
                    }

                    FilledIconButton(
                        onClick = {
                            if (input.isNotBlank() && !isSending) {
                                onSend(input, selectedMode)
                                input = ""
                            }
                        },
                        enabled = input.isNotBlank() && !isSending,
                        shape = CircleShape,
                        modifier = Modifier.size(40.dp)
                    ) {
                        if (isSending) {
                            CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp)
                        } else {
                            Icon(Icons.AutoMirrored.Filled.Send, contentDescription = "Send", modifier = Modifier.size(18.dp))
                        }
                    }
                }
            }
        }
    }

    if (citationsToShow != null) {
        ModalBottomSheet(onDismissRequest = { citationsToShow = null }) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                Text("Sources", style = MaterialTheme.typography.titleLarge)
                citationsToShow!!.forEach { src ->
                    ExamCard(contentPadding = 12.dp) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween
                        ) {
                            Text(
                                src.documentName.ifBlank { "Course Document" },
                                fontWeight = FontWeight.SemiBold,
                                modifier = Modifier.weight(1f)
                            )
                            StatusBadge("Page ${src.pageNumber}")
                        }
                        Spacer(Modifier.height(6.dp))
                        Text(
                            src.snippet,
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
                Spacer(Modifier.height(16.dp))
            }
        }
    }
}

@Composable
private fun TypingIndicatorBubble() {
    val transition = rememberInfiniteTransition(label = "typing")
    val alpha by transition.animateFloat(
        initialValue = 0.4f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(tween(600), RepeatMode.Reverse),
        label = "typingAlpha"
    )
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        CircularProgressIndicator(modifier = Modifier.size(14.dp), strokeWidth = 2.dp)
        Text(
            "Thinking...",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = alpha)
        )
    }
}
