package com.exammate.app.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
fun MarkdownText(
    markdown: String,
    color: Color = MaterialTheme.colorScheme.onSurface,
    modifier: Modifier = Modifier
) {
    val blocks = parseBlocks(markdown)
    Column(modifier = modifier, verticalArrangement = Arrangement.spacedBy(8.dp)) {
        blocks.forEach { block ->
            when (block) {
                is MdBlock.CodeBlock -> {
                    Surface(
                        color = MaterialTheme.colorScheme.surfaceVariant,
                        shape = RoundedCornerShape(10.dp),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(
                            text = block.code,
                            fontFamily = FontFamily.Monospace,
                            fontSize = 12.5.sp,
                            lineHeight = 18.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier
                                .horizontalScroll(rememberScrollState())
                                .padding(12.dp)
                        )
                    }
                }
                is MdBlock.Heading -> {
                    val style = when (block.level) {
                        1 -> MaterialTheme.typography.titleLarge
                        2 -> MaterialTheme.typography.titleMedium
                        else -> MaterialTheme.typography.titleSmall
                    }
                    Text(
                        text = parseInline(block.text, color, MaterialTheme.colorScheme.surfaceVariant),
                        style = style.copy(fontWeight = FontWeight.Bold),
                        color = color,
                        modifier = Modifier.padding(top = 4.dp)
                    )
                }
                is MdBlock.Bullet -> {
                    Row(modifier = Modifier.fillMaxWidth()) {
                        Text(
                            text = block.prefix,
                            style = MaterialTheme.typography.bodyLarge,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.padding(end = 8.dp)
                        )
                        Text(
                            text = parseInline(block.text, color, MaterialTheme.colorScheme.surfaceVariant),
                            style = MaterialTheme.typography.bodyLarge,
                            color = color,
                            modifier = Modifier.weight(1f)
                        )
                    }
                }
                is MdBlock.Paragraph -> {
                    Text(
                        text = parseInline(block.text, color, MaterialTheme.colorScheme.surfaceVariant),
                        style = MaterialTheme.typography.bodyLarge,
                        color = color
                    )
                }
            }
        }
    }
}

private sealed interface MdBlock {
    data class Heading(val level: Int, val text: String) : MdBlock
    data class Bullet(val prefix: String, val text: String) : MdBlock
    data class CodeBlock(val code: String) : MdBlock
    data class Paragraph(val text: String) : MdBlock
}

private fun parseBlocks(raw: String): List<MdBlock> {
    val lines = raw.replace("\r\n", "\n").lines()
    val result = mutableListOf<MdBlock>()
    var inCode = false
    val codeBuf = StringBuilder()

    for (line in lines) {
        val trimmed = line.trim()
        if (trimmed.startsWith("```")) {
            if (inCode) {
                result.add(MdBlock.CodeBlock(codeBuf.toString().trimEnd()))
                codeBuf.clear()
                inCode = false
            } else {
                inCode = true
            }
            continue
        }
        if (inCode) {
            codeBuf.appendLine(line)
            continue
        }
        if (trimmed.isEmpty()) continue

        when {
            trimmed.startsWith("### ") -> result.add(MdBlock.Heading(3, trimmed.removePrefix("### ").trim()))
            trimmed.startsWith("## ") -> result.add(MdBlock.Heading(2, trimmed.removePrefix("## ").trim()))
            trimmed.startsWith("# ") -> result.add(MdBlock.Heading(1, trimmed.removePrefix("# ").trim()))
            trimmed.startsWith("- ") || trimmed.startsWith("* ") ->
                result.add(MdBlock.Bullet("•", trimmed.drop(2).trim()))
            Regex("^\\d+\\.\\s+.*").matches(trimmed) -> {
                val dot = trimmed.indexOf('.')
                val num = trimmed.substring(0, dot + 1)
                result.add(MdBlock.Bullet(num, trimmed.substring(dot + 1).trim()))
            }
            else -> result.add(MdBlock.Paragraph(trimmed))
        }
    }
    if (inCode && codeBuf.isNotEmpty()) {
        result.add(MdBlock.CodeBlock(codeBuf.toString().trimEnd()))
    }
    return result
}

private fun parseInline(text: String, baseColor: Color, codeBg: Color): AnnotatedString {
    val clean = text.replace("\\*", "*").replace("\\_", "_").replace("\\#", "#")
    return buildAnnotatedString {
        var i = 0
        while (i < clean.length) {
            when {
                clean.startsWith("**", i) -> {
                    val end = clean.indexOf("**", i + 2)
                    if (end != -1) {
                        withStyle(SpanStyle(fontWeight = FontWeight.Bold, color = baseColor)) {
                            append(clean.substring(i + 2, end))
                        }
                        i = end + 2
                    } else {
                        append("**")
                        i += 2
                    }
                }
                clean.startsWith("`", i) -> {
                    val end = clean.indexOf("`", i + 1)
                    if (end != -1) {
                        withStyle(
                            SpanStyle(
                                fontFamily = FontFamily.Monospace,
                                background = codeBg,
                                fontSize = 13.sp
                            )
                        ) {
                            append(" ${clean.substring(i + 1, end)} ")
                        }
                        i = end + 1
                    } else {
                        append("`")
                        i += 1
                    }
                }
                clean.startsWith("*", i) && (i + 1 < clean.length && clean[i + 1] != ' ') -> {
                    val end = clean.indexOf("*", i + 1)
                    if (end != -1) {
                        withStyle(SpanStyle(fontStyle = FontStyle.Italic, color = baseColor)) {
                            append(clean.substring(i + 1, end))
                        }
                        i = end + 1
                    } else {
                        append("*")
                        i += 1
                    }
                }
                else -> {
                    append(clean[i])
                    i++
                }
            }
        }
    }
}
