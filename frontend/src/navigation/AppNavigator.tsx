import React from "react";
import { ActivityIndicator, Platform, StyleSheet, Text, View } from "react-native";
import { DefaultTheme, NavigationContainer, type LinkingOptions } from "@react-navigation/native";
import { createNativeStackNavigator } from "@react-navigation/native-stack";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import type { RootStackParamList } from "./types";

import { LandingScreen } from "../screens/LandingScreen";
import { LoginScreen } from "../screens/LoginScreen";
import { RegisterScreen } from "../screens/RegisterScreen";
import { DashboardScreen } from "../screens/DashboardScreen";
import { ChatScreen } from "../screens/ChatScreen";
import { MockExamsScreen } from "../screens/MockExamsScreen";
import { StudyStudioScreen } from "../screens/StudyStudioScreen";
import { ExportsScreen } from "../screens/ExportsScreen";
import { DocumentsScreen } from "../screens/DocumentsScreen";
import { IngestionScreen } from "../screens/IngestionScreen";
import { SharedDocumentsScreen } from "../screens/SharedDocumentsScreen";
import { ConversationsScreen } from "../screens/ConversationsScreen";
import { AcademicsScreen } from "../screens/AcademicsScreen";
import { SubjectDetailScreen } from "../screens/SubjectDetailScreen";
import { UsageAndPlansScreen } from "../screens/UsageAndPlansScreen";
import { ProfileScreen } from "../screens/ProfileScreen";
import { AdminConsoleScreen } from "../screens/AdminConsoleScreen";

const Stack = createNativeStackNavigator<RootStackParamList>();

const linking: LinkingOptions<RootStackParamList> = {
  prefixes: ["examate://", "http://localhost:5173", "http://localhost:8081"],
  config: {
    screens: {
      Landing: "",
      Login: "login",
      Register: "register",
      Dashboard: "dashboard",
      Chat: "chat/:conversationId?",
      MockExams: "mock-exams",
      StudyStudio: "studio",
      Exports: "exports",
      Documents: "documents",
      Ingestion: "ingestion",
      SharedDocuments: "shared",
      Conversations: "conversations",
      Academics: "academics",
      SubjectDetail: "subjects/:subjectId",
      UsageAndPlans: "usage",
      Profile: "profile",
      AdminConsole: "admin",
    },
  },
};

export function AppNavigator() {
  const { user, loading } = useAuth();
  const { colors, isDark } = useTheme();

  if (loading) {
    return (
      <View style={[styles.boot, { backgroundColor: colors.bg }]}>
        <ActivityIndicator size="large" color={colors.accent} />
        <Text style={[styles.bootText, { color: colors.textMuted }]}>
          Loading ExamAte...
        </Text>
      </View>
    );
  }

  const navTheme = {
    ...DefaultTheme,
    dark: isDark,
    colors: {
      ...DefaultTheme.colors,
      primary: colors.accent,
      background: colors.bg,
      card: colors.bgCard,
      text: colors.text,
      border: colors.border,
      notification: colors.accent,
    },
  };

  return (
    <NavigationContainer
      linking={linking}
      theme={navTheme}
      onStateChange={() => {
        if (
          Platform.OS === "web" &&
          typeof document !== "undefined" &&
          document.activeElement instanceof HTMLElement
        ) {
          document.activeElement.blur();
        }
      }}
    >
      <Stack.Navigator screenOptions={{ headerShown: false, animation: "none" }}>
        {!user ? (
          <>
            <Stack.Screen name="Landing" component={LandingScreen} />
            <Stack.Screen name="Login" component={LoginScreen} />
            <Stack.Screen name="Register" component={RegisterScreen} />
          </>
        ) : (
          <>
            <Stack.Screen name="Dashboard" component={DashboardScreen} />
            <Stack.Screen name="Chat" component={ChatScreen} />
            <Stack.Screen name="MockExams" component={MockExamsScreen} />
            <Stack.Screen name="StudyStudio" component={StudyStudioScreen} />
            <Stack.Screen name="Exports" component={ExportsScreen} />
            <Stack.Screen name="Documents" component={DocumentsScreen} />
            <Stack.Screen name="Ingestion" component={IngestionScreen} />
            <Stack.Screen name="SharedDocuments" component={SharedDocumentsScreen} />
            <Stack.Screen name="Conversations" component={ConversationsScreen} />
            <Stack.Screen name="Academics" component={AcademicsScreen} />
            <Stack.Screen name="SubjectDetail" component={SubjectDetailScreen} />
            <Stack.Screen name="UsageAndPlans" component={UsageAndPlansScreen} />
            <Stack.Screen name="Profile" component={ProfileScreen} />
            {user.role === "admin" ? (
              <Stack.Screen name="AdminConsole" component={AdminConsoleScreen} />
            ) : null}
          </>
        )}
      </Stack.Navigator>
    </NavigationContainer>
  );
}

const styles = StyleSheet.create({
  boot: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    gap: 12,
  },
  bootText: {
    fontSize: 14,
  },
});
