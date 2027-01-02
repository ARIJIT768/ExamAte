package com.exammate.app.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

val IndigoBrand = Color(0xFF4F46E5)
val TealSecondary = Color(0xFF168B84)
val EmeraldSuccess = Color(0xFF16865B)
val AmberAccent = Color(0xFFA66A13)
val RoseError = Color(0xFFC84444)

private val LightColors = lightColorScheme(
    primary = IndigoBrand,
    onPrimary = Color.White,
    primaryContainer = Color(0xFFEEF0FF),
    onPrimaryContainer = Color(0xFF3730A3),
    secondary = TealSecondary,
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFE6F4F3),
    onSecondaryContainer = Color(0xFF0F5C57),
    tertiary = EmeraldSuccess,
    background = Color(0xFFF7F8FC),
    onBackground = Color(0xFF182235),
    surface = Color(0xFFFFFFFF),
    onSurface = Color(0xFF182235),
    surfaceVariant = Color(0xFFF0F2F8),
    onSurfaceVariant = Color(0xFF657087),
    outline = Color(0xFFE1E5ED),
    error = RoseError,
    errorContainer = Color(0xFFFDECEC),
    onErrorContainer = Color(0xFF991B1B)
)

private val DarkColors = darkColorScheme(
    primary = Color(0xFF818CF8),
    onPrimary = Color(0xFF1E1B4B),
    primaryContainer = Color(0xFF312E81),
    onPrimaryContainer = Color(0xFFEEF0FF),
    secondary = Color(0xFF2DD4BF),
    onSecondary = Color(0xFF042F2E),
    secondaryContainer = Color(0xFF134E4A),
    onSecondaryContainer = Color(0xFFCCFBF1),
    tertiary = Color(0xFF34D399),
    background = Color(0xFF0E1117),
    onBackground = Color(0xFFF1F5F9),
    surface = Color(0xFF161B22),
    onSurface = Color(0xFFF1F5F9),
    surfaceVariant = Color(0xFF21262D),
    onSurfaceVariant = Color(0xFF94A3B8),
    outline = Color(0xFF2D333B),
    error = Color(0xFFF87171),
    errorContainer = Color(0xFF450A0A),
    onErrorContainer = Color(0xFFFECACA)
)

private val ExamTypography = Typography(
    displaySmall = TextStyle(
        fontWeight = FontWeight.Bold,
        fontSize = 30.sp,
        lineHeight = 36.sp,
        letterSpacing = (-0.5).sp
    ),
    headlineMedium = TextStyle(
        fontWeight = FontWeight.Bold,
        fontSize = 26.sp,
        lineHeight = 32.sp,
        letterSpacing = (-0.4).sp
    ),
    titleLarge = TextStyle(
        fontWeight = FontWeight.SemiBold,
        fontSize = 20.sp,
        lineHeight = 26.sp,
        letterSpacing = (-0.2).sp
    ),
    titleMedium = TextStyle(
        fontWeight = FontWeight.SemiBold,
        fontSize = 16.sp,
        lineHeight = 22.sp
    ),
    bodyLarge = TextStyle(
        fontWeight = FontWeight.Normal,
        fontSize = 15.5.sp,
        lineHeight = 23.sp
    ),
    bodyMedium = TextStyle(
        fontWeight = FontWeight.Normal,
        fontSize = 14.sp,
        lineHeight = 20.sp
    ),
    labelLarge = TextStyle(
        fontWeight = FontWeight.Medium,
        fontSize = 14.sp,
        lineHeight = 18.sp
    ),
    labelMedium = TextStyle(
        fontWeight = FontWeight.Medium,
        fontSize = 12.sp,
        lineHeight = 16.sp
    )
)

@Composable
fun ExamMateTheme(
    darkModeOverride: Boolean? = null,
    content: @Composable () -> Unit
) {
    val useDark = darkModeOverride ?: isSystemInDarkTheme()
    MaterialTheme(
        colorScheme = if (useDark) DarkColors else LightColors,
        typography = ExamTypography,
        content = content
    )
}
