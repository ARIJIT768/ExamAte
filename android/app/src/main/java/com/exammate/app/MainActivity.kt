package com.exammate.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.MenuBook
import androidx.compose.material.icons.filled.AutoAwesome
import androidx.compose.material.icons.filled.Bookmarks
import androidx.compose.material.icons.filled.Home
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.exammate.app.core.network.ConnectivityObserver
import com.exammate.app.ui.auth.AuthViewModel
import com.exammate.app.ui.auth.LoginScreen
import com.exammate.app.ui.auth.RegisterScreen
import com.exammate.app.ui.components.OfflineBanner
import com.exammate.app.ui.main.MainViewModel
import com.exammate.app.ui.screens.*
import com.exammate.app.ui.theme.ExamMateTheme

class MainActivity : ComponentActivity() {
    @OptIn(ExperimentalMaterial3Api::class)
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val app = application as ExamMateApp
        val connectivity = ConnectivityObserver(applicationContext)

        setContent {
            var darkMode by remember { mutableStateOf(app.tokenStore.isDarkMode()) }
            val isOnline by connectivity.isOnline.collectAsStateWithLifecycle(initialValue = connectivity.isOnlineNow())

            ExamMateTheme(darkModeOverride = darkMode) {
                val authVm: AuthViewModel = viewModel(factory = object : ViewModelProvider.Factory {
                    @Suppress("UNCHECKED_CAST")
                    override fun <T : ViewModel> create(modelClass: Class<T>): T =
                        AuthViewModel(app.tokenStore, app.apiClient) as T
                })
                val mainVm: MainViewModel = viewModel(factory = object : ViewModelProvider.Factory {
                    @Suppress("UNCHECKED_CAST")
                    override fun <T : ViewModel> create(modelClass: Class<T>): T =
                        MainViewModel(app.tokenStore, app.apiClient) as T
                })

                val authState by authVm.state.collectAsStateWithLifecycle()
                val mainState by mainVm.state.collectAsStateWithLifecycle()
                var showRegister by remember { mutableStateOf(false) }
                var selectedTab by remember { mutableIntStateOf(0) }
                var showProfile by remember { mutableStateOf(false) }
                var showPayments by remember { mutableStateOf(false) }
                val snackbarHostState = remember { SnackbarHostState() }

                LaunchedEffect(authState.user?.id) {
                    if (authState.user != null) {
                        mainVm.loadInitialData(authState.user)
                    }
                }

                LaunchedEffect(mainState.bannerMessage) {
                    val msg = mainState.bannerMessage
                    if (!msg.isNullOrBlank()) {
                        snackbarHostState.showSnackbar(msg)
                        mainVm.clearBanner()
                    }
                }

                if (authState.isCheckingSession) {
                    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        CircularProgressIndicator()
                    }
                } else if (authState.user == null) {
                    if (showRegister) {
                        RegisterScreen(
                            state = authState,
                            onSelectUniversity = { authVm.loadCourses(it) },
                            onSelectCourse = { authVm.loadSemesters(it) },
                            onRegister = { name, email, pass, uni, course, sem, enroll, dpdp, adult ->
                                authVm.register(name, email, pass, uni, course, sem, enroll, dpdp, adult)
                            },
                            onBackToLogin = {
                                authVm.clearError()
                                showRegister = false
                            }
                        )
                    } else {
                        LoginScreen(
                            state = authState,
                            onLogin = { email, pass -> authVm.login(email, pass) },
                            onNavigateToRegister = {
                                authVm.clearError()
                                showRegister = true
                            },
                            onSaveApiUrl = { authVm.updateApiBaseUrl(it) }
                        )
                    }
                } else if (mainState.readerFile != null) {
                    val doc = mainState.readerDocument
                    DocumentReaderScreen(
                        title = mainState.readerTitle,
                        pdfFile = mainState.readerFile!!,
                        initialPage = mainState.readerInitialPage,
                        onBack = { mainVm.closeDocumentReader() },
                        onAskAi = if (doc != null && doc.processingStatus == "completed") {
                            {
                                mainVm.closeDocumentReader()
                                mainVm.createConversation(doc.originalFilename, doc.subject, listOf(doc.id))
                                selectedTab = 2
                            }
                        } else null
                    )
                } else if (showPayments) {
                    PaymentsScreen(
                        account = mainState.usageSummary?.account,
                        plans = mainState.plans,
                        onBack = { showPayments = false }
                    )
                } else if (showProfile) {
                    val user = authState.user!!
                    Scaffold(
                        topBar = {
                            TopAppBar(
                                title = { Text("Profile & Settings") },
                                navigationIcon = {
                                    IconButton(onClick = { showProfile = false }) {
                                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                                    }
                                }
                            )
                        }
                    ) { inner ->
                        Box(Modifier.padding(inner)) {
                            ProfileScreen(
                                user = user,
                                state = mainState,
                                apiBaseUrl = authState.apiBaseUrl,
                                darkModeOverride = darkMode,
                                onEditNameAndEnrollment = { name, enroll ->
                                    authVm.updateProfile(
                                        fullName = name,
                                        universityId = user.profile?.university,
                                        courseId = user.profile?.course,
                                        semesterId = user.profile?.currentSemester,
                                        enrollmentId = enroll
                                    )
                                },
                                onOpenPayments = { showPayments = true },
                                onToggleDarkMode = { enabled ->
                                    darkMode = enabled
                                    app.tokenStore.setDarkMode(enabled)
                                },
                                onUpdateApiUrl = { url ->
                                    authVm.updateApiBaseUrl(url)
                                    mainVm.loadInitialData(user)
                                },
                                onDeleteAccount = { pass, onErr ->
                                    authVm.deleteAccount(pass) { err -> onErr(err) }
                                },
                                onLogout = {
                                    showProfile = false
                                    authVm.logout()
                                }
                            )
                        }
                    }
                } else {
                    val user = authState.user!!
                    val showBottomBar = !(selectedTab == 2 && mainState.activeConversation != null) &&
                        !(selectedTab == 3 && (mainState.activePaper != null || mainState.activeNote != null))
                    val navItemColors = NavigationBarItemDefaults.colors(
                        selectedIconColor = MaterialTheme.colorScheme.primary,
                        selectedTextColor = MaterialTheme.colorScheme.primary,
                        indicatorColor = MaterialTheme.colorScheme.primaryContainer
                    )
                    Scaffold(
                        snackbarHost = { SnackbarHost(snackbarHostState) },
                        bottomBar = {
                            if (showBottomBar) {
                                NavigationBar(containerColor = MaterialTheme.colorScheme.surface) {
                                    NavigationBarItem(
                                        selected = selectedTab == 0,
                                        onClick = { selectedTab = 0 },
                                        icon = { Icon(Icons.Default.Home, contentDescription = "Home") },
                                        label = { Text("Home") },
                                        colors = navItemColors
                                    )
                                    NavigationBarItem(
                                        selected = selectedTab == 1,
                                        onClick = { selectedTab = 1 },
                                        icon = { Icon(Icons.AutoMirrored.Filled.MenuBook, contentDescription = "Study") },
                                        label = { Text("Study") },
                                        colors = navItemColors
                                    )
                                    NavigationBarItem(
                                        selected = selectedTab == 2,
                                        onClick = { selectedTab = 2 },
                                        icon = { Icon(Icons.Default.AutoAwesome, contentDescription = "AI Tutor") },
                                        label = { Text("AI Tutor") },
                                        colors = navItemColors
                                    )
                                    NavigationBarItem(
                                        selected = selectedTab == 3,
                                        onClick = { selectedTab = 3 },
                                        icon = { Icon(Icons.Default.Bookmarks, contentDescription = "Library") },
                                        label = { Text("Library") },
                                        colors = navItemColors
                                    )
                                }
                            }
                        }
                    ) { innerPadding ->
                        Column(modifier = Modifier.padding(innerPadding)) {
                            OfflineBanner(isOffline = !isOnline)
                            Box(modifier = Modifier.weight(1f)) {
                                when (selectedTab) {
                                    0 -> DashboardScreen(
                                        user = user,
                                        state = mainState,
                                        onRefresh = { mainVm.loadInitialData(user) },
                                        onOpenProfile = { showProfile = true },
                                        onGoToStudy = { selectedTab = 1 },
                                        onGoToTutor = { selectedTab = 2 },
                                        onOpenConversation = { mainVm.openConversation(it) },
                                        onStartSubjectChat = { subj ->
                                            mainVm.createConversation("${subj.code} Study", subj.id, emptyList())
                                        },
                                        onGoToLibrary = { selectedTab = 3 }
                                    )
                                    1 -> LibraryScreen(
                                        state = mainState,
                                        onUploadPdf = { ctx, uri, cat, subj, desc -> mainVm.uploadPdf(ctx, uri, cat, subj, desc) },
                                        onReprocessDoc = { mainVm.reprocessDocument(it) },
                                        onDeleteDoc = { mainVm.deleteDocument(it) },
                                        onShareDoc = { id, email -> mainVm.shareDocument(id, email) },
                                        onOpenDoc = { ctx, doc -> mainVm.openDocumentPdf(ctx, doc) },
                                        onAskAiWithDoc = { doc ->
                                            mainVm.createConversation(doc.originalFilename, doc.subject, listOf(doc.id))
                                            selectedTab = 2
                                        },
                                        onRefresh = { mainVm.refreshDocuments() }
                                    )
                                    2 -> StudyScreen(
                                        state = mainState,
                                        onCreateConversation = { t, s, d -> mainVm.createConversation(t, s, d) },
                                        onOpenConversation = { mainVm.openConversation(it) },
                                        onCloseConversation = { mainVm.closeConversation() },
                                        onRenameConversation = { id, title -> mainVm.renameConversation(id, title) },
                                        onDeleteConversation = { mainVm.deleteConversation(it) },
                                        onSendMessage = { content, mode -> mainVm.sendMessage(content, mode) }
                                    )
                                    3 -> PracticeScreen(
                                        state = mainState,
                                        onGeneratePaper = { s, p, d, t -> mainVm.generateMockPaper(s, p, d, t) },
                                        onSelectPaper = { mainVm.selectPaper(it) },
                                        onExportPaperPdf = { mainVm.exportQuestionPaperPdf(it) },
                                        onGenerateNote = { s, t, topic -> mainVm.generateNote(s, t, topic) },
                                        onSelectNote = { mainVm.selectNote(it) },
                                        onGenerateFlashcards = { s, t -> mainVm.generateFlashcards(s, t) },
                                        onToggleCardMastered = { setId, cardId -> mainVm.toggleCardMastered(setId, cardId) },
                                        onRefreshExports = { mainVm.refreshExports() },
                                        onOpenExportPdf = { ctx, job -> mainVm.openExportPdf(ctx, job) }
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
