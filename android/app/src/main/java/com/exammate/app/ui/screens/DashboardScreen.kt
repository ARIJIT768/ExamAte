package com.exammate.app.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Assignment
import androidx.compose.material.icons.automirrored.filled.MenuBook
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.exammate.app.data.model.ConversationDto
import com.exammate.app.data.model.SubjectDto
import com.exammate.app.data.model.UserDto
import com.exammate.app.ui.components.*
import com.exammate.app.ui.main.MainUiState
import com.exammate.app.ui.theme.AmberAccent
import com.exammate.app.ui.theme.EmeraldSuccess
import com.exammate.app.ui.theme.IndigoBrand
import com.exammate.app.ui.theme.TealSecondary

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DashboardScreen(
    user: UserDto,
    state: MainUiState,
    onRefresh: () -> Unit,
    onOpenProfile: () -> Unit,
    onGoToStudy: () -> Unit,
    onGoToTutor: () -> Unit,
    onOpenConversation: (ConversationDto) -> Unit,
    onStartSubjectChat: (SubjectDto) -> Unit,
    onGoToLibrary: () -> Unit
) {
    val profile = user.profile
    var searchQuery by remember { mutableStateOf("") }
    var selectedSubject by remember { mutableStateOf<SubjectDto?>(null) }

    val filteredSubjects = remember(state.subjects, searchQuery) {
        if (searchQuery.isBlank()) state.subjects
        else state.subjects.filter {
            it.name.contains(searchQuery, ignoreCase = true) ||
                it.code.contains(searchQuery, ignoreCase = true)
        }
    }

    PullToRefreshBox(
        isRefreshing = state.isLoading,
        onRefresh = onRefresh,
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
    ) {
        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(20.dp)
        ) {
            // Header
            item {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            "Hello, ${user.fullName.substringBefore(" ")}",
                            style = MaterialTheme.typography.headlineMedium
                        )
                        Spacer(Modifier.height(2.dp))
                        val academicLine = listOfNotNull(
                            safeLabel(profile?.universityName),
                            safeLabel(profile?.courseName),
                            safeLabel(profile?.semesterName)
                        ).joinToString(" · ").ifBlank { "Complete your academic profile" }
                        Text(
                            academicLine,
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                    Surface(
                        onClick = onOpenProfile,
                        shape = CircleShape,
                        color = MaterialTheme.colorScheme.primaryContainer,
                        modifier = Modifier.size(42.dp)
                    ) {
                        Box(contentAlignment = Alignment.Center) {
                            Text(
                                user.fullName.take(1).uppercase(),
                                style = MaterialTheme.typography.titleMedium,
                                color = MaterialTheme.colorScheme.onPrimaryContainer
                            )
                        }
                    }
                }
            }

            // Search Field
            item {
                OutlinedTextField(
                    value = searchQuery,
                    onValueChange = { searchQuery = it },
                    placeholder = { Text("Search a subject, topic or question") },
                    leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
                    singleLine = true,
                    shape = RoundedCornerShape(12.dp),
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedContainerColor = MaterialTheme.colorScheme.surface,
                        unfocusedContainerColor = MaterialTheme.colorScheme.surface,
                        focusedBorderColor = MaterialTheme.colorScheme.primary,
                        unfocusedBorderColor = MaterialTheme.colorScheme.outline
                    ),
                    modifier = Modifier.fillMaxWidth()
                )
            }

            if (state.isLoading && state.subjects.isEmpty()) {
                items(3) { ShimmerCardPlaceholder(84.dp) }
            }

            // Continue Studying
            val latestConv = state.conversations.firstOrNull()
            item {
                SectionHeader("Continue studying")
                Spacer(Modifier.height(10.dp))
                if (latestConv != null) {
                    ExamCard(onClick = {
                        onOpenConversation(latestConv)
                        onGoToTutor()
                    }) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            TintedIconBox(Icons.Default.ChatBubbleOutline, MaterialTheme.colorScheme.primary)
                            Spacer(Modifier.width(12.dp))
                            Column(modifier = Modifier.weight(1f)) {
                                Text(
                                    latestConv.title,
                                    style = MaterialTheme.typography.titleMedium,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis
                                )
                                Spacer(Modifier.height(2.dp))
                                Text(
                                    stripMarkdown(latestConv.lastMessagePreview).ifBlank { "${latestConv.messageCount} messages" },
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis
                                )
                            }
                            TextButton(onClick = {
                                onOpenConversation(latestConv)
                                onGoToTutor()
                            }) { Text("Continue") }
                        }
                    }
                } else {
                    EmptyStateView(
                        icon = Icons.AutoMirrored.Filled.MenuBook,
                        title = "Start your first session",
                        subtitle = "Browse your subjects or ask the AI Tutor a question.",
                        actionLabel = "Browse subjects",
                        onAction = onGoToStudy
                    )
                }
            }

            // Quick Actions (2x2 Grid)
            item {
                SectionHeader("Quick actions")
                Spacer(Modifier.height(10.dp))
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        QuickActionTile(
                            icon = Icons.Default.AutoAwesome,
                            label = "Ask AI Tutor",
                            tint = MaterialTheme.colorScheme.primary,
                            onClick = onGoToTutor,
                            modifier = Modifier.weight(1f)
                        )
                        QuickActionTile(
                            icon = Icons.AutoMirrored.Filled.Assignment,
                            label = "Practise PYQs",
                            tint = TealSecondary,
                            onClick = onGoToLibrary,
                            modifier = Modifier.weight(1f)
                        )
                    }
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        QuickActionTile(
                            icon = Icons.Default.EditNote,
                            label = "Revision notes",
                            tint = AmberAccent,
                            onClick = onGoToLibrary,
                            modifier = Modifier.weight(1f)
                        )
                        QuickActionTile(
                            icon = Icons.AutoMirrored.Filled.MenuBook,
                            label = "Browse subjects",
                            tint = EmeraldSuccess,
                            onClick = onGoToStudy,
                            modifier = Modifier.weight(1f)
                        )
                    }
                }
            }

            // My Subjects
            if (filteredSubjects.isNotEmpty()) {
                val subjectAccents = listOf(
                    IndigoBrand,
                    TealSecondary,
                    AmberAccent,
                    EmeraldSuccess
                )
                item {
                    SectionHeader(
                        title = "My subjects",
                        actionLabel = "View all",
                        onAction = onGoToStudy
                    )
                }
                items(filteredSubjects.take(4).withIndex().toList(), key = { "home_subj_${it.value.id}" }) { (idx, subj) ->
                    val accent = subjectAccents[idx % subjectAccents.size]
                    ExamCard(onClick = { selectedSubject = subj }) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Surface(
                                color = accent.copy(alpha = 0.12f),
                                shape = RoundedCornerShape(10.dp)
                            ) {
                                Text(
                                    text = subj.code.take(8),
                                    style = MaterialTheme.typography.labelMedium,
                                    color = accent,
                                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 8.dp)
                                )
                            }
                            Spacer(Modifier.width(12.dp))
                            Column(modifier = Modifier.weight(1f)) {
                                Text(
                                    subj.name,
                                    style = MaterialTheme.typography.titleMedium,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis
                                )
                                Text(
                                    "${subj.credits} credits · ${subj.semesterName.ifBlank { "Semester ${subj.semesterNumber}" }}",
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                            Icon(
                                Icons.Default.ChevronRight,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }
            }
        }
    }

    if (selectedSubject != null) {
        val subj = selectedSubject!!
        ModalBottomSheet(onDismissRequest = { selectedSubject = null }) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 20.dp, vertical = 8.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                StatusBadge(subj.code)
                Text(subj.name, style = MaterialTheme.typography.titleLarge)
                if (subj.description.isNotBlank()) {
                    Text(
                        subj.description,
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                if (subj.units.isNotEmpty()) {
                    Text("Syllabus units", style = MaterialTheme.typography.titleMedium)
                    subj.units.forEach { unit ->
                        ExamCard(contentPadding = 12.dp) {
                            Text("Unit ${unit.unitNumber}: ${unit.title}", fontWeight = FontWeight.SemiBold)
                            if (unit.topics.isNotEmpty()) {
                                Spacer(Modifier.height(4.dp))
                                Text(
                                    unit.topics.joinToString(" · "),
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }
                    }
                }
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Button(
                        onClick = {
                            selectedSubject = null
                            onStartSubjectChat(subj)
                            onGoToTutor()
                        },
                        modifier = Modifier.weight(1f)
                    ) { Text("Ask AI Tutor") }
                    OutlinedButton(
                        onClick = {
                            selectedSubject = null
                            onGoToLibrary()
                        },
                        modifier = Modifier.weight(1f)
                    ) { Text("Practise") }
                }
                Spacer(Modifier.height(16.dp))
            }
        }
    }
}

@Composable
private fun QuickActionTile(
    icon: ImageVector,
    label: String,
    tint: androidx.compose.ui.graphics.Color,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    ExamCard(onClick = onClick, modifier = modifier, contentPadding = 14.dp) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            TintedIconBox(icon = icon, tint = tint, size = 36.dp)
            Spacer(Modifier.width(10.dp))
            Text(
                label,
                style = MaterialTheme.typography.labelLarge,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
        }
    }
}
