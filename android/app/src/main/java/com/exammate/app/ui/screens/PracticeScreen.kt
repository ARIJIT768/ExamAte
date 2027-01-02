package com.exammate.app.ui.screens

import android.content.Context
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.Assignment
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.exammate.app.data.model.ExportJobDto
import com.exammate.app.data.model.FlashcardSetDto
import com.exammate.app.data.model.GeneratedNoteDto
import com.exammate.app.data.model.QuestionPaperDto
import com.exammate.app.ui.components.*
import com.exammate.app.ui.main.MainUiState
import com.exammate.app.ui.theme.AmberAccent
import com.exammate.app.ui.theme.EmeraldSuccess
import com.exammate.app.ui.theme.RoseError

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PracticeScreen(
    state: MainUiState,
    onGeneratePaper: (subjectId: String, patternId: String?, difficulty: String, title: String) -> Unit,
    onSelectPaper: (QuestionPaperDto?) -> Unit,
    onExportPaperPdf: (String) -> Unit,
    onGenerateNote: (subjectId: String, title: String, topic: String) -> Unit,
    onSelectNote: (GeneratedNoteDto?) -> Unit,
    onGenerateFlashcards: (subjectId: String, title: String) -> Unit,
    onToggleCardMastered: (setId: String, cardId: String) -> Unit,
    onRefreshExports: () -> Unit,
    onOpenExportPdf: (Context, ExportJobDto) -> Unit
) {
    val context = LocalContext.current
    var tabIndex by remember { mutableIntStateOf(0) }
    var showNewPaperDialog by remember { mutableStateOf(false) }
    var showNewNoteDialog by remember { mutableStateOf(false) }
    var showNewFlashcardDialog by remember { mutableStateOf(false) }
    var activeFlashcardSetId by remember { mutableStateOf<String?>(null) }

    state.activePaper?.let { paper ->
        PaperDetailView(
            paper = paper,
            onBack = { onSelectPaper(null) },
            onExportPdf = { onExportPaperPdf(paper.id) }
        )
        return
    }

    state.activeNote?.let { note ->
        NoteDetailView(
            note = note,
            onBack = { onSelectNote(null) }
        )
        return
    }

    state.flashcardSets.find { it.id == activeFlashcardSetId }?.let { set ->
        FlashcardStudyView(
            set = set,
            onBack = { activeFlashcardSetId = null },
            onToggleMastered = { cardId -> onToggleCardMastered(set.id, cardId) }
        )
        return
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 12.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text("Practice & Exports", style = MaterialTheme.typography.headlineMedium)
            if (state.isGenerating) {
                CircularProgressIndicator(modifier = Modifier.size(22.dp), strokeWidth = 2.dp)
            }
        }

        ScrollableTabRow(selectedTabIndex = tabIndex, edgePadding = 12.dp) {
            Tab(selected = tabIndex == 0, onClick = { tabIndex = 0 }, text = { Text("Mock Papers") })
            Tab(selected = tabIndex == 1, onClick = { tabIndex = 1 }, text = { Text("Unit Notes") })
            Tab(selected = tabIndex == 2, onClick = { tabIndex = 2 }, text = { Text("Flashcards") })
            Tab(selected = tabIndex == 3, onClick = { tabIndex = 3 }, text = { Text("PDF Exports") })
        }

        when (tabIndex) {
            0 -> {
                LazyColumn(
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    if (state.questionPapers.isEmpty()) {
                        item {
                            EmptyStateView(
                                icon = Icons.AutoMirrored.Filled.Assignment,
                                title = "No mock papers yet",
                                subtitle = "Generate a blueprint-validated mock paper grounded in your notes.",
                                actionLabel = "Generate Mock Paper",
                                onAction = if (state.subjects.isNotEmpty() && !state.isGenerating) {
                                    { showNewPaperDialog = true }
                                } else null
                            )
                        }
                    } else {
                        item {
                            Button(
                                onClick = { showNewPaperDialog = true },
                                enabled = state.subjects.isNotEmpty() && !state.isGenerating,
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Icon(Icons.Default.AutoAwesome, contentDescription = null)
                                Spacer(Modifier.width(8.dp))
                                Text("Generate Blueprint Mock Paper")
                            }
                        }
                        items(state.questionPapers, key = { it.id }) { paper ->
                            ExamCard(onClick = { onSelectPaper(paper) }) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Text(paper.title, style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                                    StatusBadge("${paper.maximumMarks}M")
                                }
                                Spacer(Modifier.height(6.dp))
                                Text(
                                    "${paper.subjectName ?: paper.subjectCode ?: "Mock Paper"} • ${paper.durationMinutes} min • ${paper.items.size} questions",
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }
                    }
                }
            }

            1 -> {
                LazyColumn(
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    if (state.generatedNotes.isEmpty()) {
                        item {
                            EmptyStateView(
                                icon = Icons.Default.EditNote,
                                title = "No unit notes yet",
                                subtitle = "Generate structured definitions, formulas, worked examples, and exam tips.",
                                actionLabel = "Generate Unit Notes",
                                onAction = if (state.subjects.isNotEmpty() && !state.isGenerating) {
                                    { showNewNoteDialog = true }
                                } else null
                            )
                        }
                    } else {
                        item {
                            Button(
                                onClick = { showNewNoteDialog = true },
                                enabled = state.subjects.isNotEmpty() && !state.isGenerating,
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Icon(Icons.Default.EditNote, contentDescription = null)
                                Spacer(Modifier.width(8.dp))
                                Text("Generate Structured Unit Notes")
                            }
                        }
                        items(state.generatedNotes, key = { it.id }) { note ->
                            ExamCard(onClick = { onSelectNote(note) }) {
                                Text(note.title, style = MaterialTheme.typography.titleMedium)
                                Spacer(Modifier.height(4.dp))
                                Text(
                                    note.subjectName ?: "Study Notes",
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }
                    }
                }
            }

            2 -> {
                LazyColumn(
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    if (state.flashcardSets.isEmpty()) {
                        item {
                            EmptyStateView(
                                icon = Icons.Default.Style,
                                title = "No flashcard sets yet",
                                subtitle = "Create active-recall flashcards from any subject.",
                                actionLabel = "Generate Flashcards",
                                onAction = if (state.subjects.isNotEmpty() && !state.isGenerating) {
                                    { showNewFlashcardDialog = true }
                                } else null
                            )
                        }
                    } else {
                        item {
                            Button(
                                onClick = { showNewFlashcardDialog = true },
                                enabled = state.subjects.isNotEmpty() && !state.isGenerating,
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Icon(Icons.Default.Style, contentDescription = null)
                                Spacer(Modifier.width(8.dp))
                                Text("Generate 10 Flashcards")
                            }
                        }
                        items(state.flashcardSets, key = { it.id }) { set ->
                            val masteredCount = set.cards.count { it.mastered }
                            val progress = if (set.cards.isNotEmpty()) masteredCount.toFloat() / set.cards.size else 0f
                            ExamCard(onClick = { activeFlashcardSetId = set.id }) {
                                Text(set.title, style = MaterialTheme.typography.titleMedium)
                                Spacer(Modifier.height(4.dp))
                                Text(
                                    "${set.subjectName ?: "Subject"} • $masteredCount / ${set.cards.size} mastered",
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                                Spacer(Modifier.height(8.dp))
                                LinearProgressIndicator(
                                    progress = { progress },
                                    modifier = Modifier.fillMaxWidth().height(6.dp),
                                    trackColor = MaterialTheme.colorScheme.surfaceVariant
                                )
                            }
                        }
                    }
                }
            }

            3 -> {
                LazyColumn(
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    item {
                        OutlinedButton(onClick = onRefreshExports, modifier = Modifier.fillMaxWidth()) {
                            Icon(Icons.Default.Refresh, contentDescription = null)
                            Spacer(Modifier.width(8.dp))
                            Text("Refresh Export Status")
                        }
                    }
                    if (state.exports.isEmpty()) {
                        item {
                            EmptyStateView(
                                icon = Icons.Default.PictureAsPdf,
                                title = "No PDF exports yet",
                                subtitle = "Open any mock paper and tap Export PDF to render a printable paper."
                            )
                        }
                    } else {
                        items(state.exports, key = { it.id }) { job ->
                            val color = when (job.status) {
                                "completed" -> EmeraldSuccess
                                "failed" -> RoseError
                                else -> AmberAccent
                            }
                            ExamCard(onClick = {
                                if (job.status == "completed") onOpenExportPdf(context, job)
                            }) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Text(
                                        job.title.ifBlank { formatExportType(job.exportType) },
                                        style = MaterialTheme.typography.titleMedium,
                                        modifier = Modifier.weight(1f)
                                    )
                                    StatusBadge(formatDocStatus(job.status), color)
                                }
                                if (job.status == "completed") {
                                    Spacer(Modifier.height(6.dp))
                                    Text(
                                        "Tap to open or share PDF",
                                        style = MaterialTheme.typography.bodyMedium,
                                        color = MaterialTheme.colorScheme.primary
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    if (showNewPaperDialog) {
        var selectedSubjectId by remember { mutableStateOf(state.subjects.firstOrNull()?.id ?: "") }
        var selectedPatternId by remember { mutableStateOf(state.examPatterns.firstOrNull()?.id) }
        var difficulty by remember { mutableStateOf("medium") }
        var title by remember { mutableStateOf("") }
        var subjExpanded by remember { mutableStateOf(false) }
        var patExpanded by remember { mutableStateOf(false) }

        AlertDialog(
            onDismissRequest = { showNewPaperDialog = false },
            title = { Text("Generate Mock Paper") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    OutlinedTextField(
                        value = title,
                        onValueChange = { title = it },
                        label = { Text("Paper Title (Optional)") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    ExposedDropdownMenuBox(
                        expanded = subjExpanded,
                        onExpandedChange = { subjExpanded = !subjExpanded }
                    ) {
                        OutlinedTextField(
                            value = state.subjects.find { it.id == selectedSubjectId }?.let { "${it.code}: ${it.name}" } ?: "",
                            onValueChange = {},
                            readOnly = true,
                            label = { Text("Subject") },
                            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = subjExpanded) },
                            modifier = Modifier.fillMaxWidth().menuAnchor(MenuAnchorType.PrimaryNotEditable)
                        )
                        ExposedDropdownMenu(expanded = subjExpanded, onDismissRequest = { subjExpanded = false }) {
                            state.subjects.forEach { subj ->
                                DropdownMenuItem(
                                    text = { Text("${subj.code}: ${subj.name}") },
                                    onClick = {
                                        selectedSubjectId = subj.id
                                        subjExpanded = false
                                    }
                                )
                            }
                        }
                    }
                    if (state.examPatterns.isNotEmpty()) {
                        ExposedDropdownMenuBox(
                            expanded = patExpanded,
                            onExpandedChange = { patExpanded = !patExpanded }
                        ) {
                            OutlinedTextField(
                                value = state.examPatterns.find { it.id == selectedPatternId }?.name ?: "Default Blueprint",
                                onValueChange = {},
                                readOnly = true,
                                label = { Text("Exam Blueprint") },
                                trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = patExpanded) },
                                modifier = Modifier.fillMaxWidth().menuAnchor(MenuAnchorType.PrimaryNotEditable)
                            )
                            ExposedDropdownMenu(expanded = patExpanded, onDismissRequest = { patExpanded = false }) {
                                state.examPatterns.forEach { pat ->
                                    DropdownMenuItem(
                                        text = { Text("${pat.name} (${pat.externalMarks}M)") },
                                        onClick = {
                                            selectedPatternId = pat.id
                                            patExpanded = false
                                        }
                                    )
                                }
                            }
                        }
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        listOf("easy", "medium", "hard").forEach { diff ->
                            FilterChip(
                                selected = difficulty == diff,
                                onClick = { difficulty = diff },
                                label = { Text(diff.replaceFirstChar { it.uppercase() }) }
                            )
                        }
                    }
                }
            },
            confirmButton = {
                Button(
                    enabled = selectedSubjectId.isNotBlank(),
                    onClick = {
                        onGeneratePaper(selectedSubjectId, selectedPatternId, difficulty, title)
                        showNewPaperDialog = false
                    }
                ) { Text("Generate") }
            },
            dismissButton = {
                TextButton(onClick = { showNewPaperDialog = false }) { Text("Cancel") }
            }
        )
    }

    if (showNewNoteDialog) {
        var selectedSubjectId by remember { mutableStateOf(state.subjects.firstOrNull()?.id ?: "") }
        var title by remember { mutableStateOf("") }
        var topic by remember { mutableStateOf("") }
        var subjExpanded by remember { mutableStateOf(false) }

        AlertDialog(
            onDismissRequest = { showNewNoteDialog = false },
            title = { Text("Generate Unit Notes") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    OutlinedTextField(
                        value = title,
                        onValueChange = { title = it },
                        label = { Text("Note Title (Optional)") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    OutlinedTextField(
                        value = topic,
                        onValueChange = { topic = it },
                        label = { Text("Unit / Topic (e.g., AVL Trees & B-Trees)") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    ExposedDropdownMenuBox(
                        expanded = subjExpanded,
                        onExpandedChange = { subjExpanded = !subjExpanded }
                    ) {
                        OutlinedTextField(
                            value = state.subjects.find { it.id == selectedSubjectId }?.let { "${it.code}: ${it.name}" } ?: "",
                            onValueChange = {},
                            readOnly = true,
                            label = { Text("Subject") },
                            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = subjExpanded) },
                            modifier = Modifier.fillMaxWidth().menuAnchor(MenuAnchorType.PrimaryNotEditable)
                        )
                        ExposedDropdownMenu(expanded = subjExpanded, onDismissRequest = { subjExpanded = false }) {
                            state.subjects.forEach { subj ->
                                DropdownMenuItem(
                                    text = { Text("${subj.code}: ${subj.name}") },
                                    onClick = {
                                        selectedSubjectId = subj.id
                                        subjExpanded = false
                                    }
                                )
                            }
                        }
                    }
                }
            },
            confirmButton = {
                Button(
                    enabled = selectedSubjectId.isNotBlank(),
                    onClick = {
                        onGenerateNote(selectedSubjectId, title, topic)
                        showNewNoteDialog = false
                    }
                ) { Text("Generate") }
            },
            dismissButton = {
                TextButton(onClick = { showNewNoteDialog = false }) { Text("Cancel") }
            }
        )
    }

    if (showNewFlashcardDialog) {
        var selectedSubjectId by remember { mutableStateOf(state.subjects.firstOrNull()?.id ?: "") }
        var title by remember { mutableStateOf("") }
        var subjExpanded by remember { mutableStateOf(false) }

        AlertDialog(
            onDismissRequest = { showNewFlashcardDialog = false },
            title = { Text("Generate Flashcard Set") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    OutlinedTextField(
                        value = title,
                        onValueChange = { title = it },
                        label = { Text("Topic / Title") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    ExposedDropdownMenuBox(
                        expanded = subjExpanded,
                        onExpandedChange = { subjExpanded = !subjExpanded }
                    ) {
                        OutlinedTextField(
                            value = state.subjects.find { it.id == selectedSubjectId }?.let { "${it.code}: ${it.name}" } ?: "",
                            onValueChange = {},
                            readOnly = true,
                            label = { Text("Subject") },
                            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = subjExpanded) },
                            modifier = Modifier.fillMaxWidth().menuAnchor(MenuAnchorType.PrimaryNotEditable)
                        )
                        ExposedDropdownMenu(expanded = subjExpanded, onDismissRequest = { subjExpanded = false }) {
                            state.subjects.forEach { subj ->
                                DropdownMenuItem(
                                    text = { Text("${subj.code}: ${subj.name}") },
                                    onClick = {
                                        selectedSubjectId = subj.id
                                        subjExpanded = false
                                    }
                                )
                            }
                        }
                    }
                }
            },
            confirmButton = {
                Button(
                    enabled = selectedSubjectId.isNotBlank(),
                    onClick = {
                        onGenerateFlashcards(selectedSubjectId, title)
                        showNewFlashcardDialog = false
                    }
                ) { Text("Generate") }
            },
            dismissButton = {
                TextButton(onClick = { showNewFlashcardDialog = false }) { Text("Cancel") }
            }
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun PaperDetailView(
    paper: QuestionPaperDto,
    onBack: () -> Unit,
    onExportPdf: () -> Unit
) {
    var showAnswerKey by remember { mutableStateOf(false) }

    Column(modifier = Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        TopAppBar(
            title = { Text(paper.title, maxLines = 1) },
            navigationIcon = {
                IconButton(onClick = onBack) {
                    Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                }
            },
            actions = {
                TextButton(onClick = onExportPdf) {
                    Icon(Icons.Default.PictureAsPdf, contentDescription = null)
                    Spacer(Modifier.width(4.dp))
                    Text("Export PDF")
                }
            }
        )

        LazyColumn(
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            item {
                ExamCard {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                "${paper.maximumMarks} Marks • ${paper.durationMinutes} Min • ${paper.difficulty.uppercase()}",
                                fontWeight = FontWeight.SemiBold
                            )
                            Spacer(Modifier.height(4.dp))
                            Text(
                                "AI-generated practice paper (Not an official university paper).",
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                        Switch(checked = showAnswerKey, onCheckedChange = { showAnswerKey = it })
                    }
                    Text(
                        if (showAnswerKey) "Answer Key & Rubrics: Visible" else "Tap switch to reveal Answer Key",
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.primary
                    )
                }
            }
            items(paper.items, key = { it.id }) { q ->
                ExamCard {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        StatusBadge("${q.sectionName} • ${q.questionNumber}")
                        StatusBadge("${q.marks} Marks", AmberAccent)
                    }
                    Spacer(Modifier.height(8.dp))
                    Text(q.questionText, style = MaterialTheme.typography.bodyLarge)
                    if (q.options.isNotEmpty()) {
                        Spacer(Modifier.height(6.dp))
                        q.options.forEach { opt ->
                            Text("• $opt", style = MaterialTheme.typography.bodyMedium)
                        }
                    }
                    if (showAnswerKey && (q.correctAnswer.isNotBlank() || q.markingRubric.isNotEmpty())) {
                        Spacer(Modifier.height(10.dp))
                        HorizontalDivider()
                        Spacer(Modifier.height(8.dp))
                        if (q.correctAnswer.isNotBlank()) {
                            Text("Answer:", style = MaterialTheme.typography.labelMedium, color = EmeraldSuccess)
                            Text(q.correctAnswer, style = MaterialTheme.typography.bodyMedium)
                        }
                        if (q.markingRubric.isNotEmpty()) {
                            Spacer(Modifier.height(4.dp))
                            Text("Marking Rubric:", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
                            q.markingRubric.forEach { pt ->
                                Text("✓ $pt", style = MaterialTheme.typography.bodyMedium)
                            }
                        }
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun NoteDetailView(
    note: GeneratedNoteDto,
    onBack: () -> Unit
) {
    val content = note.contentJson
    Column(modifier = Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        TopAppBar(
            title = { Text(note.title, maxLines = 1) },
            navigationIcon = {
                IconButton(onClick = onBack) {
                    Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                }
            }
        )
        LazyColumn(
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            if (content == null) {
                item {
                    EmptyStateView(Icons.Default.EditNote, "No structured content", "Note payload is empty.")
                }
            } else {
                if (content.importantDefinitions.isNotEmpty()) {
                    item { SectionHeader("Important Definitions") }
                    items(content.importantDefinitions) { def ->
                        ExamCard {
                            Text(def.term, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.primary)
                            Spacer(Modifier.height(4.dp))
                            MarkdownText(def.definition)
                        }
                    }
                }
                if (content.coreConcepts.isNotEmpty()) {
                    item {
                        SectionHeader("Core Concepts")
                        Spacer(Modifier.height(6.dp))
                        ExamCard {
                            content.coreConcepts.forEach { c ->
                                MarkdownText("• $c")
                                Spacer(Modifier.height(4.dp))
                            }
                        }
                    }
                }
                if (content.keyFormulasOrAlgorithms.isNotEmpty()) {
                    item {
                        SectionHeader("Formulas & Algorithms")
                        Spacer(Modifier.height(6.dp))
                        ExamCard {
                            content.keyFormulasOrAlgorithms.forEach { f ->
                                MarkdownText("• $f")
                                Spacer(Modifier.height(4.dp))
                            }
                        }
                    }
                }
                if (content.workedExamples.isNotEmpty()) {
                    item {
                        SectionHeader("Worked Examples")
                        Spacer(Modifier.height(6.dp))
                        ExamCard {
                            content.workedExamples.forEach { ex ->
                                MarkdownText(ex)
                                Spacer(Modifier.height(6.dp))
                            }
                        }
                    }
                }
                if (content.examTips.isNotEmpty()) {
                    item {
                        SectionHeader("Exam Tips")
                        Spacer(Modifier.height(6.dp))
                        ExamCard(containerColor = MaterialTheme.colorScheme.secondaryContainer.copy(alpha = 0.35f)) {
                            content.examTips.forEach { tip ->
                                Text("★ $tip", style = MaterialTheme.typography.bodyMedium)
                                Spacer(Modifier.height(4.dp))
                            }
                        }
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun FlashcardStudyView(
    set: FlashcardSetDto,
    onBack: () -> Unit,
    onToggleMastered: (String) -> Unit
) {
    var index by remember { mutableIntStateOf(0) }
    var flipped by remember { mutableStateOf(false) }
    var showHint by remember { mutableStateOf(false) }
    val cards = set.cards

    Column(modifier = Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        TopAppBar(
            title = { Text(set.title) },
            navigationIcon = {
                IconButton(onClick = onBack) {
                    Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                }
            }
        )
        if (cards.isEmpty()) {
            EmptyStateView(Icons.Default.Style, "Empty set", "No flashcards in this set.")
        } else {
            val card = cards[index.coerceIn(0, cards.lastIndex)]
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(20.dp),
                verticalArrangement = Arrangement.SpaceBetween
            ) {
                Column {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Text("Card ${index + 1} of ${cards.size}", style = MaterialTheme.typography.labelMedium)
                        StatusBadge(card.difficulty.uppercase(), AmberAccent)
                    }
                    Spacer(Modifier.height(8.dp))
                    LinearProgressIndicator(
                        progress = { (index + 1).toFloat() / cards.size.toFloat() },
                        modifier = Modifier.fillMaxWidth().height(6.dp)
                    )
                }

                ExamCard(
                    onClick = { flipped = !flipped },
                    modifier = Modifier.weight(1f).padding(vertical = 16.dp)
                ) {
                    Column(
                        modifier = Modifier.fillMaxSize(),
                        verticalArrangement = Arrangement.Center,
                        horizontalAlignment = Alignment.CenterHorizontally
                    ) {
                        StatusBadge(if (flipped) "Answer" else "Question")
                        Spacer(Modifier.height(16.dp))
                        MarkdownText(if (flipped) card.back else card.front)
                        if (!flipped && card.hint.isNotBlank()) {
                            Spacer(Modifier.height(12.dp))
                            if (showHint) {
                                Text("Hint: ${card.hint}", style = MaterialTheme.typography.bodyMedium, color = AmberAccent)
                            } else {
                                TextButton(onClick = { showHint = true }) { Text("Show Hint") }
                            }
                        }
                        Spacer(Modifier.height(16.dp))
                        Text(
                            "Tap card to flip",
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    OutlinedButton(
                        enabled = index > 0,
                        onClick = { index--; flipped = false; showHint = false }
                    ) { Text("Previous") }

                    FilledTonalButton(onClick = { onToggleMastered(card.id) }) {
                        Icon(
                            if (card.mastered) Icons.Default.CheckCircle else Icons.Default.RadioButtonUnchecked,
                            contentDescription = null
                        )
                        Spacer(Modifier.width(6.dp))
                        Text(if (card.mastered) "Mastered" else "Master")
                    }

                    Button(
                        enabled = index < cards.lastIndex,
                        onClick = { index++; flipped = false; showHint = false }
                    ) { Text("Next") }
                }
            }
        }
    }
}
