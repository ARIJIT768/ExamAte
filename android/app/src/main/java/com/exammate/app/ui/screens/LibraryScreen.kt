package com.exammate.app.ui.screens

import android.content.Context
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.OpenInNew
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.exammate.app.data.model.DocumentDto
import com.exammate.app.ui.components.*
import com.exammate.app.ui.main.MainUiState
import com.exammate.app.ui.theme.AmberAccent
import com.exammate.app.ui.theme.EmeraldSuccess
import com.exammate.app.ui.theme.RoseError

private val DOC_CATEGORIES = listOf(
    "notes" to "Class Notes",
    "pyq" to "Past Year Paper",
    "syllabus" to "Syllabus PDF",
    "reference" to "Reference Book",
    "assignment" to "Assignment"
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LibraryScreen(
    state: MainUiState,
    onUploadPdf: (Context, Uri, String, String?, String) -> Unit,
    onReprocessDoc: (String) -> Unit,
    onDeleteDoc: (String) -> Unit,
    onShareDoc: (String, String) -> Unit,
    onOpenDoc: (Context, DocumentDto) -> Unit,
    onAskAiWithDoc: (DocumentDto) -> Unit,
    onRefresh: () -> Unit
) {
    val context = LocalContext.current
    var tabIndex by remember { mutableIntStateOf(0) }
    var searchQuery by remember { mutableStateOf("") }
    var pendingUri by remember { mutableStateOf<Uri?>(null) }
    var shareDocTarget by remember { mutableStateOf<DocumentDto?>(null) }
    var deleteDocTarget by remember { mutableStateOf<DocumentDto?>(null) }
    var detailDocTarget by remember { mutableStateOf<DocumentDto?>(null) }

    val pdfPicker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument()
    ) { uri ->
        if (uri != null) pendingUri = uri
    }

    Scaffold(
        floatingActionButton = {
            if (tabIndex == 0 && state.documents.isNotEmpty()) {
                ExtendedFloatingActionButton(
                    onClick = { pdfPicker.launch(arrayOf("application/pdf")) },
                    icon = {
                        if (state.isUploading) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(20.dp),
                                strokeWidth = 2.dp,
                                color = MaterialTheme.colorScheme.onPrimary
                            )
                        } else {
                            Icon(Icons.Default.UploadFile, contentDescription = null)
                        }
                    },
                    text = { Text(if (state.isUploading) "Uploading..." else "Upload PDF") },
                    containerColor = MaterialTheme.colorScheme.primary,
                    contentColor = MaterialTheme.colorScheme.onPrimary
                )
            }
        }
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .background(MaterialTheme.colorScheme.background)
        ) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp, vertical = 12.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text("Study Library", style = MaterialTheme.typography.headlineMedium)
                IconButton(onClick = onRefresh) {
                    Icon(Icons.Default.Refresh, contentDescription = "Refresh")
                }
            }

            OutlinedTextField(
                value = searchQuery,
                onValueChange = { searchQuery = it },
                placeholder = { Text("Search PDFs by name or subject...") },
                leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
                singleLine = true,
                shape = RoundedCornerShape(14.dp),
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp)
            )
            Spacer(Modifier.height(10.dp))

            TabRow(selectedTabIndex = tabIndex) {
                Tab(selected = tabIndex == 0, onClick = { tabIndex = 0 }, text = { Text("My PDFs (${state.documents.size})") })
                Tab(selected = tabIndex == 1, onClick = { tabIndex = 1 }, text = { Text("Shared (${state.sharedDocuments.size})") })
            }

            val baseList = if (tabIndex == 0) state.documents else state.sharedDocuments
            val list = remember(baseList, searchQuery) {
                if (searchQuery.isBlank()) baseList
                else baseList.filter {
                    it.originalFilename.contains(searchQuery, ignoreCase = true) ||
                        (it.subjectName?.contains(searchQuery, ignoreCase = true) == true) ||
                        (it.subjectCode?.contains(searchQuery, ignoreCase = true) == true)
                }
            }

            PullToRefreshBox(
                isRefreshing = state.isLoading,
                onRefresh = onRefresh,
                modifier = Modifier.weight(1f)
            ) {
                LazyColumn(
                    modifier = Modifier.fillMaxSize(),
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    if (list.isEmpty()) {
                        item {
                            EmptyStateView(
                                icon = Icons.Default.PictureAsPdf,
                                title = if (tabIndex == 0) "No PDFs found" else "No shared PDFs",
                                subtitle = if (tabIndex == 0) {
                                    "Upload your lecture notes, syllabi, or PYQs to power grounded answers."
                                } else {
                                    "PDFs shared with your email by classmates appear here."
                                },
                                actionLabel = if (tabIndex == 0) "Upload PDF" else null,
                                onAction = if (tabIndex == 0) {
                                    { pdfPicker.launch(arrayOf("application/pdf")) }
                                } else null
                            )
                        }
                    } else {
                        items(list, key = { it.id }) { doc ->
                            DocumentCard(
                                doc = doc,
                                onTap = { detailDocTarget = doc },
                                onOpen = { onOpenDoc(context, doc) },
                                onAskAi = if (doc.processingStatus == "completed") { { onAskAiWithDoc(doc) } } else null
                            )
                        }
                    }
                }
            }
        }
    }

    if (detailDocTarget != null) {
        val doc = detailDocTarget!!
        ModalBottomSheet(onDismissRequest = { detailDocTarget = null }) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 20.dp, vertical = 8.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Text(doc.originalFilename, style = MaterialTheme.typography.titleLarge)
                Text(
                    listOfNotNull(
                        doc.subjectName,
                        formatDocCategory(doc.documentCategory),
                        if (doc.pageCount > 0) "${doc.pageCount} pages" else null
                    ).joinToString(" • "),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                if (doc.processingError.isNotBlank()) {
                    Text(doc.processingError, color = RoseError, style = MaterialTheme.typography.bodyMedium)
                }
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Button(
                        onClick = {
                            detailDocTarget = null
                            onOpenDoc(context, doc)
                        },
                        modifier = Modifier.weight(1f)
                    ) {
                        Icon(Icons.AutoMirrored.Filled.OpenInNew, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(6.dp))
                        Text("Open PDF")
                    }
                    if (doc.processingStatus == "completed") {
                        FilledTonalButton(
                            onClick = {
                                detailDocTarget = null
                                onAskAiWithDoc(doc)
                            },
                            modifier = Modifier.weight(1f)
                        ) {
                            Icon(Icons.Default.AutoAwesome, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("Ask AI")
                        }
                    }
                }
                if (doc.isOwner) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        if (doc.processingStatus == "failed") {
                            OutlinedButton(
                                onClick = {
                                    detailDocTarget = null
                                    onReprocessDoc(doc.id)
                                },
                                modifier = Modifier.weight(1f)
                            ) {
                                Text("Reprocess")
                            }
                        }
                        OutlinedButton(
                            onClick = {
                                detailDocTarget = null
                                shareDocTarget = doc
                            },
                            modifier = Modifier.weight(1f)
                        ) {
                            Icon(Icons.Default.Share, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(4.dp))
                            Text("Share")
                        }
                        OutlinedButton(
                            onClick = {
                                detailDocTarget = null
                                deleteDocTarget = doc
                            },
                            colors = ButtonDefaults.outlinedButtonColors(contentColor = RoseError),
                            modifier = Modifier.weight(1f)
                        ) {
                            Icon(Icons.Default.Delete, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(4.dp))
                            Text("Delete")
                        }
                    }
                }
                Spacer(Modifier.height(16.dp))
            }
        }
    }

    if (pendingUri != null) {
        var category by remember { mutableStateOf("notes") }
        var subjectId by remember { mutableStateOf(state.subjects.firstOrNull()?.id) }
        var description by remember { mutableStateOf("") }
        var catExpanded by remember { mutableStateOf(false) }

        AlertDialog(
            onDismissRequest = { pendingUri = null },
            title = { Text("Upload Study PDF") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    ExposedDropdownMenuBox(
                        expanded = catExpanded,
                        onExpandedChange = { catExpanded = !catExpanded }
                    ) {
                        OutlinedTextField(
                            value = DOC_CATEGORIES.find { it.first == category }?.second ?: category,
                            onValueChange = {},
                            readOnly = true,
                            label = { Text("Category") },
                            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = catExpanded) },
                            modifier = Modifier
                                .fillMaxWidth()
                                .menuAnchor(MenuAnchorType.PrimaryNotEditable)
                        )
                        ExposedDropdownMenu(
                            expanded = catExpanded,
                            onDismissRequest = { catExpanded = false }
                        ) {
                            DOC_CATEGORIES.forEach { (key, label) ->
                                DropdownMenuItem(
                                    text = { Text(label) },
                                    onClick = {
                                        category = key
                                        catExpanded = false
                                    }
                                )
                            }
                        }
                    }
                    if (state.subjects.isNotEmpty()) {
                        var subjExpanded by remember { mutableStateOf(false) }
                        ExposedDropdownMenuBox(
                            expanded = subjExpanded,
                            onExpandedChange = { subjExpanded = !subjExpanded }
                        ) {
                            OutlinedTextField(
                                value = state.subjects.find { it.id == subjectId }?.name ?: "General",
                                onValueChange = {},
                                readOnly = true,
                                label = { Text("Subject") },
                                trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = subjExpanded) },
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .menuAnchor(MenuAnchorType.PrimaryNotEditable)
                            )
                            ExposedDropdownMenu(
                                expanded = subjExpanded,
                                onDismissRequest = { subjExpanded = false }
                            ) {
                                state.subjects.forEach { subj ->
                                    DropdownMenuItem(
                                        text = { Text("${subj.code}: ${subj.name}") },
                                        onClick = {
                                            subjectId = subj.id
                                            subjExpanded = false
                                        }
                                    )
                                }
                            }
                        }
                    }
                    OutlinedTextField(
                        value = description,
                        onValueChange = { description = it },
                        label = { Text("Notes / Unit Description (Optional)") },
                        modifier = Modifier.fillMaxWidth()
                    )
                    Text(
                        "By uploading, you attest you are authorized to use this material for personal study.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            },
            confirmButton = {
                Button(onClick = {
                    onUploadPdf(context, pendingUri!!, category, subjectId, description)
                    pendingUri = null
                }) { Text("Upload & Index") }
            },
            dismissButton = {
                TextButton(onClick = { pendingUri = null }) { Text("Cancel") }
            }
        )
    }

    if (shareDocTarget != null) {
        var recipientEmail by remember { mutableStateOf("") }
        AlertDialog(
            onDismissRequest = { shareDocTarget = null },
            title = { Text("Share Document") },
            text = {
                OutlinedTextField(
                    value = recipientEmail,
                    onValueChange = { recipientEmail = it },
                    label = { Text("Classmate Email") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )
            },
            confirmButton = {
                Button(
                    enabled = recipientEmail.isNotBlank(),
                    onClick = {
                        onShareDoc(shareDocTarget!!.id, recipientEmail)
                        shareDocTarget = null
                    }
                ) { Text("Share") }
            },
            dismissButton = {
                TextButton(onClick = { shareDocTarget = null }) { Text("Cancel") }
            }
        )
    }

    if (deleteDocTarget != null) {
        ConfirmActionDialog(
            title = "Delete PDF?",
            message = "Permanently delete \"${deleteDocTarget!!.originalFilename}\" and its indexed chunks?",
            onConfirm = {
                onDeleteDoc(deleteDocTarget!!.id)
                deleteDocTarget = null
            },
            onDismiss = { deleteDocTarget = null }
        )
    }
}

@Composable
private fun DocumentCard(
    doc: DocumentDto,
    onTap: () -> Unit,
    onOpen: () -> Unit,
    onAskAi: (() -> Unit)?
) {
    val statusColor = when (doc.processingStatus) {
        "completed" -> EmeraldSuccess
        "failed", "scanned_unsupported" -> RoseError
        else -> AmberAccent
    }
    ExamCard(onClick = onTap) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically
        ) {
            TintedIconBox(Icons.Default.PictureAsPdf, statusColor)
            Spacer(Modifier.width(12.dp))
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    doc.originalFilename,
                    style = MaterialTheme.typography.titleMedium,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
                Spacer(Modifier.height(2.dp))
                Text(
                    listOfNotNull(
                        doc.subjectCode,
                        formatDocCategory(doc.documentCategory),
                        if (doc.pageCount > 0) "${doc.pageCount}p" else null
                    ).joinToString(" • "),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            StatusBadge(formatDocStatus(doc.processingStatus), statusColor)
        }
        if (onAskAi != null) {
            Spacer(Modifier.height(8.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                TextButton(onClick = onOpen, contentPadding = PaddingValues(horizontal = 8.dp)) {
                    Icon(Icons.AutoMirrored.Filled.OpenInNew, contentDescription = null, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(4.dp))
                    Text("Open")
                }
                TextButton(onClick = onAskAi, contentPadding = PaddingValues(horizontal = 8.dp)) {
                    Icon(Icons.Default.AutoAwesome, contentDescription = null, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(4.dp))
                    Text("Ask AI")
                }
            }
        }
    }
}
