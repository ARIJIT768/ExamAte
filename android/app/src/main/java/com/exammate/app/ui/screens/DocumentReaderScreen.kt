package com.exammate.app.ui.screens

import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.pdf.PdfRenderer
import android.os.ParcelFileDescriptor
import android.util.LruCache
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowLeft
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.AutoAwesome
import androidx.compose.material.icons.filled.ErrorOutline
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DocumentReaderScreen(
    title: String,
    pdfFile: File,
    initialPage: Int = 1,
    onBack: () -> Unit,
    onAskAi: (() -> Unit)? = null
) {
    var pageCount by remember { mutableIntStateOf(0) }
    var currentPage by remember { mutableIntStateOf((initialPage - 1).coerceAtLeast(0)) }
    var bitmap by remember { mutableStateOf<Bitmap?>(null) }
    var isLoadingPage by remember { mutableStateOf(true) }
    var errorMessage by remember { mutableStateOf<String?>(null) }
    var scale by remember { mutableFloatStateOf(1f) }
    var offsetX by remember { mutableFloatStateOf(0f) }
    var offsetY by remember { mutableFloatStateOf(0f) }

    val cache = remember(pdfFile.absolutePath) {
        object : LruCache<Int, Bitmap>(4) {
            override fun entryRemoved(evicted: Boolean, key: Int, oldValue: Bitmap, newValue: Bitmap?) {
                if (evicted && !oldValue.isRecycled) {
                    oldValue.recycle()
                }
            }
        }
    }

    var rendererHolder by remember { mutableStateOf<Pair<ParcelFileDescriptor, PdfRenderer>?>(null) }

    DisposableEffect(pdfFile.absolutePath) {
        onDispose {
            try {
                rendererHolder?.second?.close()
                rendererHolder?.first?.close()
                cache.evictAll()
            } catch (_: Exception) {}
        }
    }

    LaunchedEffect(pdfFile.absolutePath) {
        withContext(Dispatchers.IO) {
            try {
                val pfd = ParcelFileDescriptor.open(pdfFile, ParcelFileDescriptor.MODE_READ_ONLY)
                val renderer = PdfRenderer(pfd)
                rendererHolder = pfd to renderer
                pageCount = renderer.pageCount
                currentPage = currentPage.coerceIn(0, (renderer.pageCount - 1).coerceAtLeast(0))
            } catch (e: Exception) {
                errorMessage = "Unable to open PDF: ${e.localizedMessage ?: "Unsupported file"}"
                isLoadingPage = false
            }
        }
    }

    LaunchedEffect(rendererHolder, currentPage) {
        val renderer = rendererHolder?.second ?: return@LaunchedEffect
        if (currentPage !in 0 until renderer.pageCount) return@LaunchedEffect
        isLoadingPage = true
        errorMessage = null
        scale = 1f
        offsetX = 0f
        offsetY = 0f

        val cached = cache.get(currentPage)
        if (cached != null && !cached.isRecycled) {
            bitmap = cached
            isLoadingPage = false
            return@LaunchedEffect
        }

        val rendered = withContext(Dispatchers.IO) {
            try {
                renderer.openPage(currentPage).use { page ->
                    val targetWidth = 1440
                    val targetHeight = ((page.height.toFloat() / page.width.toFloat()) * targetWidth).toInt().coerceAtLeast(1)
                    val bmp = Bitmap.createBitmap(targetWidth, targetHeight, Bitmap.Config.ARGB_8888)
                    bmp.eraseColor(Color.WHITE)
                    page.render(bmp, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY)
                    bmp
                }
            } catch (e: Exception) {
                errorMessage = "Failed to render page ${currentPage + 1}"
                null
            }
        }
        if (rendered != null) {
            cache.put(currentPage, rendered)
            bitmap = rendered
        }
        isLoadingPage = false
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text(
                            title,
                            style = MaterialTheme.typography.titleMedium,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                        if (pageCount > 0) {
                            Text(
                                "Page ${currentPage + 1} of $pageCount",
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
                },
                actions = {
                    if (onAskAi != null) {
                        IconButton(onClick = onAskAi) {
                            Icon(Icons.Default.AutoAwesome, contentDescription = "Ask AI about document")
                        }
                    }
                }
            )
        },
        bottomBar = {
            if (pageCount > 0) {
                Surface(tonalElevation = 2.dp) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 16.dp, vertical = 8.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        OutlinedButton(
                            enabled = currentPage > 0,
                            onClick = { currentPage-- }
                        ) {
                            Icon(Icons.AutoMirrored.Filled.KeyboardArrowLeft, contentDescription = "Previous page")
                            Text("Prev")
                        }
                        Text(
                            "${currentPage + 1} / $pageCount",
                            style = MaterialTheme.typography.labelLarge
                        )
                        OutlinedButton(
                            enabled = currentPage < pageCount - 1,
                            onClick = { currentPage++ }
                        ) {
                            Text("Next")
                            Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = "Next page")
                        }
                    }
                }
            }
        }
    ) { padding ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .background(MaterialTheme.colorScheme.surfaceVariant),
            contentAlignment = Alignment.Center
        ) {
            when {
                errorMessage != null -> {
                    Column(
                        horizontalAlignment = Alignment.CenterHorizontally,
                        modifier = Modifier.padding(24.dp)
                    ) {
                        Icon(
                            Icons.Default.ErrorOutline,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.error,
                            modifier = Modifier.size(40.dp)
                        )
                        Spacer(Modifier.height(8.dp))
                        Text(errorMessage!!, style = MaterialTheme.typography.bodyMedium)
                    }
                }
                isLoadingPage -> {
                    CircularProgressIndicator()
                }
                bitmap != null -> {
                    Image(
                        bitmap = bitmap!!.asImageBitmap(),
                        contentDescription = "PDF Page ${currentPage + 1}",
                        contentScale = ContentScale.Fit,
                        modifier = Modifier
                            .fillMaxSize()
                            .pointerInput(Unit) {
                                detectTransformGestures { _, pan, zoom, _ ->
                                    val newScale = (scale * zoom).coerceIn(1f, 3.5f)
                                    scale = newScale
                                    if (newScale > 1f) {
                                        offsetX += pan.x
                                        offsetY += pan.y
                                    } else {
                                        offsetX = 0f
                                        offsetY = 0f
                                    }
                                }
                            }
                            .graphicsLayer(
                                scaleX = scale,
                                scaleY = scale,
                                translationX = offsetX,
                                translationY = offsetY
                            )
                            .padding(8.dp)
                    )
                }
            }
        }
    }
}
