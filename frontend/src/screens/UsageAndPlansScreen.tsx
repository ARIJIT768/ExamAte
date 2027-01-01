import React, { useCallback, useEffect, useState } from "react";
import { StyleSheet, Text, useWindowDimensions, View } from "react-native";
import { Check, Wallet } from "lucide-react-native";
import { AppShell } from "../components/AppShell";
import { AppButton, Badge, Card, ErrorState, LoadingBlock, PageHeader, ResponsiveGrid } from "../components/ui";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import { api, peekApiCache, peekApiList } from "../lib/api";
import type { BillingPlan, UsageSummaryResponse } from "../types";

const TASK_LABELS: Record<string, string> = {
  chat: "Study Assistant Q&A",
  mock_exam: "Mock Exam Paper",
  question_paper: "Mock Exam Paper",
  notes: "Revision Notes Sheet",
  flashcards: "Flashcard Deck",
  evaluate: "Practice Answer Check",
  answer_evaluation: "Practice Answer Check",
  ocr: "Scanned Page Text Reading",
  export: "Printable PDF Creation",
};

export function UsageAndPlansScreen() {
  const { colors } = useTheme();
  const { showToast } = useToast();
  const { width } = useWindowDimensions();
  const isWide = width >= 860;

  const cachedUsage = peekApiCache<UsageSummaryResponse>("/gateway/usage/");
  const cachedPlans = peekApiList<BillingPlan>("/billing/plans/");
  const [usage, setUsage] = useState<UsageSummaryResponse | null>(() => cachedUsage);
  const [plans, setPlans] = useState<BillingPlan[]>(() => cachedPlans ?? []);
  const [loading, setLoading] = useState(() => !cachedUsage && !cachedPlans);
  const [loadError, setLoadError] = useState("");
  const [upgradingSlug, setUpgradingSlug] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoadError("");
    try {
      const [u, p] = await Promise.all([api.getUsageSummary(), api.getPlans()]);
      setUsage(u);
      setPlans(p);
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Could not load plan and usage summary.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleCheckout = async (plan: BillingPlan) => {
    setUpgradingSlug(plan.slug);
    try {
      const res = await api.checkoutPlan(plan.slug);
      showToast(res.detail || `Switched to ${plan.name}`, "success");
      await loadData();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not switch plan", "error");
    } finally {
      setUpgradingSlug(null);
    }
  };

  const account = usage?.account;

  return (
    <AppShell activeRoute="UsageAndPlans" mobileTitle="Usage & Plans">
      <PageHeader
        title="Usage & Plans"
        subtitle="Track your monthly study points, scanned pages, printable downloads, and study plans."
        hideOnMobile
      />

      {loading ? (
        <LoadingBlock label="Loading plan and usage summary..." />
      ) : loadError && !usage && plans.length === 0 ? (
        <ErrorState message={loadError} onRetry={() => void loadData()} />
      ) : (
        <>
          {account ? (
            <ResponsiveGrid minItemWidth={190}>
              <Card>
                <Text style={[styles.statLabel, { color: colors.textMuted }]}>
                  Study Points Left
                </Text>
                <Text style={[styles.statValue, { color: colors.accent }]}>
                  {account.credits_remaining} / {account.monthly_credits_limit}
                </Text>
              </Card>
              <Card>
                <Text style={[styles.statLabel, { color: colors.textMuted }]}>
                  Scanned Pages Left
                </Text>
                <Text style={[styles.statValue, { color: colors.text }]}>
                  {account.ocr_pages_remaining} / {account.ocr_pages_limit}
                </Text>
              </Card>
              <Card>
                <Text style={[styles.statLabel, { color: colors.textMuted }]}>
                  Printable PDFs Left
                </Text>
                <Text style={[styles.statValue, { color: colors.text }]}>
                  {account.exports_remaining} / {account.exports_limit}
                </Text>
              </Card>
              <Card>
                <Text style={[styles.statLabel, { color: colors.textMuted }]}>
                  Current Plan
                </Text>
                <Text style={[styles.statValue, { color: colors.text }]}>
                  {account.plan_tier.toUpperCase()}
                </Text>
              </Card>
            </ResponsiveGrid>
          ) : null}

          <ResponsiveGrid minItemWidth={240}>
            {plans.map((plan) => {
              const isCurrent = account?.plan_tier === plan.plan_tier;
              return (
                <Card key={plan.id} style={styles.planCard}>
                  <View style={styles.planTop}>
                    <View>
                      <Text style={[styles.planName, { color: colors.text }]}>{plan.name}</Text>
                      <Text style={[styles.planPrice, { color: colors.accent }]}>
                        {plan.price_inr === 0
                          ? "Free"
                          : `₹${plan.price_inr} / ${plan.billing_cycle}`}
                      </Text>
                    </View>
                    {isCurrent ? <Badge label="Current Plan" tone="success" /> : null}
                  </View>

                  <View style={styles.featureList}>
                    <View style={styles.featureRow}>
                      <Check size={14} color={colors.success} strokeWidth={1.8} />
                      <Text style={[styles.featureText, { color: colors.text }]}>
                        {plan.monthly_credits} study points/month
                      </Text>
                    </View>
                    <View style={styles.featureRow}>
                      <Check size={14} color={colors.success} strokeWidth={1.8} />
                      <Text style={[styles.featureText, { color: colors.text }]}>
                        {plan.ocr_pages_limit} scanned PDF pages/month
                      </Text>
                    </View>
                    <View style={styles.featureRow}>
                      <Check size={14} color={colors.success} strokeWidth={1.8} />
                      <Text style={[styles.featureText, { color: colors.text }]}>
                        {plan.exports_limit} printable PDFs/month
                      </Text>
                    </View>
                    <View style={styles.featureRow}>
                      <Check size={14} color={colors.success} strokeWidth={1.8} />
                      <Text style={[styles.featureText, { color: colors.text }]}>
                        {plan.storage_limit_mb >= 1024
                          ? `${Math.round(plan.storage_limit_mb / 1024)} GB`
                          : `${plan.storage_limit_mb} MB`}{" "}
                        private PDF storage
                      </Text>
                    </View>
                    {plan.features
                      .filter(
                        (feat) =>
                          !/\b(credits?|ocr|exports?|storage)\b/i.test(feat)
                      )
                      .map((feat, idx) => (
                        <View key={idx} style={styles.featureRow}>
                          <Check size={14} color={colors.success} strokeWidth={1.8} />
                          <Text style={[styles.featureText, { color: colors.textMuted }]}>
                            {feat}
                          </Text>
                        </View>
                      ))}
                  </View>

                  <AppButton
                    title={isCurrent ? "Active Plan" : `Switch to ${plan.name}`}
                    variant={isCurrent ? "outline" : "primary"}
                    disabled={isCurrent}
                    loading={upgradingSlug === plan.slug}
                    icon={
                      isCurrent ? undefined : (
                        <Wallet size={14} color="#ffffff" strokeWidth={1.65} />
                      )
                    }
                    onPress={() => void handleCheckout(plan)}
                  />
                </Card>
              );
            })}
          </ResponsiveGrid>

          <Card>
            <Text style={[styles.sectionTitle, { color: colors.text }]}>
              Recent Study Activity
            </Text>
            {!usage?.recent_entries?.length ? (
              <Text style={[styles.muted, { color: colors.textMuted }]}>
                No recent study activity recorded yet this month.
              </Text>
            ) : (
              usage.recent_entries.slice(0, 12).map((entry) => (
                <View
                  key={entry.id}
                  style={[styles.activityRow, { borderBottomColor: colors.border }]}
                >
                  <View style={{ flex: 1, gap: 2 }}>
                    <Text style={[styles.activityTitle, { color: colors.text }]}>
                      {TASK_LABELS[entry.task_class] || entry.task_class}
                    </Text>
                    <Text style={[styles.muted, { color: colors.textMuted }]}>
                      {new Date(entry.created_at).toLocaleString()}
                    </Text>
                  </View>
                  <Badge
                    label={`${entry.credits_charged} pts`}
                    tone={entry.status === "refunded" ? "warning" : "accent"}
                  />
                </View>
              ))
            )}
          </Card>
        </>
      )}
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
    fontWeight: "500",
  },
  statValue: {
    fontSize: 22,
    fontWeight: "700",
  },
  planCard: {
    flex: 1,
    justifyContent: "space-between",
    gap: 14,
  },
  planTop: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "flex-start",
    gap: 8,
  },
  planName: {
    fontSize: 17,
    fontWeight: "600",
  },
  planPrice: {
    fontSize: 20,
    fontWeight: "700",
    marginTop: 2,
  },
  featureList: {
    gap: 7,
  },
  featureRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  featureText: {
    fontSize: 13,
    flex: 1,
  },
  sectionTitle: {
    fontSize: 16,
    fontWeight: "600",
  },
  muted: {
    fontSize: 12.5,
  },
  activityRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingVertical: 10,
    borderBottomWidth: 1,
    gap: 10,
  },
  activityTitle: {
    fontSize: 13.5,
    fontWeight: "600",
  },
});
