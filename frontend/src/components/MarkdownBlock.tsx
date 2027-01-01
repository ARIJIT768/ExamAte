import React, { useMemo } from "react";
import { ScrollView, StyleSheet, Text, View } from "react-native";
import { useTheme } from "../context/ThemeContext";
import { RADIUS } from "../theme/colors";

interface MarkdownBlockProps {
  content: string;
}

/**
 * Lightweight cross-platform Markdown renderer supporting headings, bullet lists,
 * numbered lists, bold spans, inline code, and code blocks without DOM dependencies.
 */
export const MarkdownBlock = React.memo(function MarkdownBlock({
  content,
}: MarkdownBlockProps) {
  const { colors } = useTheme();
  const blocks = useMemo(() => parseBlocks(content || ""), [content]);

  return (
    <View style={styles.container}>
      {blocks.map((block, idx) => {
        if (block.type === "code") {
          return (
            <ScrollView
              key={idx}
              horizontal
              showsHorizontalScrollIndicator={false}
              style={[
                styles.codeBlock,
                { flexGrow: 0, flexShrink: 0, backgroundColor: colors.bgElevated, borderColor: colors.border },
              ]}
              contentContainerStyle={styles.codeBlockInner}
            >
              <Text selectable style={[styles.codeText, { color: colors.text }]}>
                {block.text}
              </Text>
            </ScrollView>
          );
        }
        if (block.type === "h1" || block.type === "h2" || block.type === "h3") {
          const fontSize = block.type === "h1" ? 18 : block.type === "h2" ? 16 : 14.5;
          return (
            <Text selectable key={idx} style={[styles.heading, { color: colors.text, fontSize }]}>
              {renderInline(block.text, colors.text, colors.bgElevated)}
            </Text>
          );
        }
        if (block.type === "ul" || block.type === "ol") {
          return (
            <View key={idx} style={styles.list}>
              {block.items.map((item, j) => (
                <View key={j} style={styles.listRow}>
                  <Text style={[styles.bullet, { color: colors.accent }]}>
                    {block.type === "ol" ? `${j + 1}.` : "•"}
                  </Text>
                  <Text selectable style={[styles.body, { color: colors.text, flex: 1 }]}>
                    {renderInline(item, colors.text, colors.bgElevated)}
                  </Text>
                </View>
              ))}
            </View>
          );
        }
        if (block.type === "p") {
          return (
            <Text selectable key={idx} style={[styles.body, { color: colors.text }]}>
              {renderInline(block.text, colors.text, colors.bgElevated)}
            </Text>
          );
        }
        return null;
      })}
    </View>
  );
});

type Block =
  | { type: "p"; text: string }
  | { type: "h1" | "h2" | "h3"; text: string }
  | { type: "code"; text: string }
  | { type: "ul" | "ol"; items: string[] };

function parseBlocks(raw: string): Block[] {
  const lines = raw.replace(/\r\n/g, "\n").split("\n");
  const blocks: Block[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) {
      i++;
      continue;
    }
    if (line.trim().startsWith("```")) {
      const codeLines: string[] = [];
      i++;
      while (i < lines.length && !lines[i].trim().startsWith("```")) {
        codeLines.push(lines[i]);
        i++;
      }
      i++;
      blocks.push({ type: "code", text: codeLines.join("\n") });
      continue;
    }
    if (line.startsWith("### ")) {
      blocks.push({ type: "h3", text: line.slice(4).trim() });
      i++;
      continue;
    }
    if (line.startsWith("## ")) {
      blocks.push({ type: "h2", text: line.slice(3).trim() });
      i++;
      continue;
    }
    if (line.startsWith("# ")) {
      blocks.push({ type: "h1", text: line.slice(2).trim() });
      i++;
      continue;
    }
    if (/^\s*[-*]\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^\s*[-*]\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*[-*]\s+/, "").trim());
        i++;
      }
      blocks.push({ type: "ul", items });
      continue;
    }
    if (/^\s*\d+\.\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*\d+\.\s+/, "").trim());
        i++;
      }
      blocks.push({ type: "ol", items });
      continue;
    }
    const paraLines: string[] = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !lines[i].trim().startsWith("```") &&
      !lines[i].startsWith("#") &&
      !/^\s*[-*]\s+/.test(lines[i]) &&
      !/^\s*\d+\.\s+/.test(lines[i])
    ) {
      paraLines.push(lines[i].trim());
      i++;
    }
    blocks.push({ type: "p", text: paraLines.join(" ") });
  }
  return blocks;
}

function renderInline(text: string, textColor: string, codeBg: string) {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <Text key={idx} style={{ fontWeight: "700", color: textColor }}>
          {part.slice(2, -2)}
        </Text>
      );
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <Text
          key={idx}
          style={{
            fontFamily: "monospace",
            fontSize: 12.5,
            backgroundColor: codeBg,
            color: textColor,
          }}
        >
          {` ${part.slice(1, -1)} `}
        </Text>
      );
    }
    return part;
  });
}

const styles = StyleSheet.create({
  container: {
    gap: 8,
  },
  heading: {
    fontWeight: "600",
    marginTop: 4,
  },
  body: {
    fontSize: 14,
    lineHeight: 21,
  },
  list: {
    gap: 5,
    paddingLeft: 4,
  },
  listRow: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: 8,
  },
  bullet: {
    fontSize: 14,
    fontWeight: "700",
    lineHeight: 21,
    minWidth: 14,
  },
  codeBlock: {
    borderRadius: RADIUS.md,
    borderWidth: 1,
  },
  codeBlockInner: {
    padding: 12,
  },
  codeText: {
    fontFamily: "monospace",
    fontSize: 12.5,
    lineHeight: 18,
  },
});
