import React, { useCallback, useEffect, useState } from "react";
import { StyleSheet, Text, useWindowDimensions, View } from "react-native";
import { RefreshCw, ShieldCheck } from "lucide-react-native";
import { AppShell } from "../components/AppShell";
import { AppButton, Badge, Card, LoadingBlock, PageHeader } from "../components/ui";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import { api } from "../lib/api";
import type { AdminTelemetryResponse } from "../types";

export function AdminConsoleScreen() {
  const { colors } = useTheme();
  const { showToast } = useToast();
  const { width } = useWindowDimensions();
  const isWide = width >= 860;

  const [data, setData] = useState<AdminTelemetryResponse | null>(null);
  const [loading, setLoading] = useState(true);

  const loadData = useCallback(async () => {
    try {
      setData(await api.getAdminTelemetry());
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not load admin overview", "error");
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleAction = async (
    slug: string,
    action: "enable" | "disable" | "reset_circuit" | "reset_budget"
  ) => {
    try {
      const res = await api.adminProviderAction(slug, action);
      showToast(res.detail || "Updated provider", "success");
      await loadData();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Action failed", "error");
    }
  };

  return (
    <AppShell activeRoute="AdminConsole">
      <PageHeader
        title="Admin Console"
        subtitle="Monitor service status, study activity volume, and provider controls."
        right={
          <AppButton
            title="Refresh"
            variant="outline"
            small
            icon={<RefreshCw size={14} color={colors.text} strokeWidth={1.65} />}
            onPress={() => void loadData()}
          />
        }
      />

      {loading ? (
        <LoadingBlock label="Loading service overview..." />
      ) : data ? (
        <>
          <View style={[styles.row, isWide && styles.rowWide]}>
            <Card style={styles.statCard}>
              <Text style={[styles.statLabel, { color: colors.textMuted }]}>Total Requests</Text>
              <Text style={[styles.statValue, { color: colors.text }]}>
                {data.telemetry.total_calls}
              </Text>
            </Card>
            <Card style={styles.statCard}>
              <Text style={[styles.statLabel, { color: colors.textMuted }]}>
                Typical Response Time
              </Text>
              <Text style={[styles.statValue, { color: colors.text }]}>
                {Math.round(data.telemetry.p50_latency_ms)} ms
              </Text>
            </Card>
            <Card style={styles.statCard}>
              <Text style={[styles.statLabel, { color: colors.textMuted }]}>Total Cost</Text>
              <Text style={[styles.statValue, { color: colors.accent }]}>
                ${Number(data.telemetry.total_cost_usd).toFixed(4)}
              </Text>
            </Card>
          </View>

          <View style={styles.list}>
            {data.providers.map((provider) => (
              <Card key={provider.id}>
                <View style={styles.provHeader}>
                  <View style={styles.provLeft}>
                    <ShieldCheck size={17} color={colors.accent} strokeWidth={1.65} />
                    <View>
                      <Text style={[styles.provName, { color: colors.text }]}>
                        {provider.name}
                      </Text>
                      <Text style={[styles.muted, { color: colors.textMuted }]}>
                        Daily budget used: {provider.budget_usage_percent}%
                      </Text>
                    </View>
                  </View>
                  <Badge
                    label={provider.is_enabled ? "Active" : "Paused"}
                    tone={provider.is_enabled ? "success" : "warning"}
                  />
                </View>

                <View style={styles.actions}>
                  <AppButton
                    title={provider.is_enabled ? "Pause" : "Enable"}
                    variant="outline"
                    small
                    onPress={() =>
                      void handleAction(provider.slug, provider.is_enabled ? "disable" : "enable")
                    }
                  />
                  <AppButton
                    title="Reset Health"
                    variant="secondary"
                    small
                    onPress={() => void handleAction(provider.slug, "reset_circuit")}
                  />
                  <AppButton
                    title="Reset Daily Budget"
                    variant="outline"
                    small
                    onPress={() => void handleAction(provider.slug, "reset_budget")}
                  />
                </View>
              </Card>
            ))}
          </View>
        </>
      ) : null}
    </AppShell>
  );
}

const styles = StyleSheet.create({
  row: {
    gap: 12,
  },
  rowWide: {
    flexDirection: "row",
  },
  statCard: {
    flex: 1,
    gap: 4,
  },
  statLabel: {
    fontSize: 12.5,
  },
  statValue: {
    fontSize: 22,
    fontWeight: "700",
  },
  list: {
    gap: 12,
  },
  provHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    gap: 10,
  },
  provLeft: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  provName: {
    fontSize: 15.5,
    fontWeight: "600",
  },
  muted: {
    fontSize: 12.5,
  },
  actions: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 8,
  },
});
