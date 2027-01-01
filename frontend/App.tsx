import React from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { StatusBar } from "expo-status-bar";
import { SafeAreaProvider } from "react-native-safe-area-context";
import { AuthProvider } from "./src/context/AuthContext";
import { ThemeProvider, useTheme } from "./src/context/ThemeContext";
import { ToastProvider } from "./src/context/ToastContext";
import { ToastBanner } from "./src/components/ToastBanner";
import { AppNavigator } from "./src/navigation/AppNavigator";
import { useOtaUpdates } from "./src/lib/useOtaUpdates";

class AppErrorBoundary extends React.Component<
  { children: React.ReactNode },
  { hasError: boolean; message: string }
> {
  constructor(props: { children: React.ReactNode }) {
    super(props);
    this.state = { hasError: false, message: "" };
  }

  static getDerivedStateFromError(error: Error) {
    return { hasError: true, message: error?.message || "Unexpected rendering error" };
  }

  render() {
    if (this.state.hasError) {
      return (
        <View style={errStyles.wrap}>
          <Text style={errStyles.title}>Something went wrong</Text>
          <Text selectable style={errStyles.msg}>
            {this.state.message}
          </Text>
          <Pressable
            onPress={() => this.setState({ hasError: false, message: "" })}
            style={errStyles.btn}
          >
            <Text style={errStyles.btnText}>Reload Screen</Text>
          </Pressable>
        </View>
      );
    }
    return this.props.children;
  }
}

function RootContent() {
  const { isDark } = useTheme();
  useOtaUpdates();
  return (
    <>
      <StatusBar style={isDark ? "light" : "dark"} />
      <AppNavigator />
      <ToastBanner />
    </>
  );
}

export default function App() {
  return (
    <SafeAreaProvider>
      <ThemeProvider>
        <ToastProvider>
          <AppErrorBoundary>
            <AuthProvider>
              <RootContent />
            </AuthProvider>
          </AppErrorBoundary>
        </ToastProvider>
      </ThemeProvider>
    </SafeAreaProvider>
  );
}

const errStyles = StyleSheet.create({
  wrap: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    padding: 24,
    gap: 12,
    backgroundColor: "#F7F8FC",
  },
  title: {
    fontSize: 18,
    fontWeight: "700",
    color: "#182235",
  },
  msg: {
    fontSize: 14,
    color: "#657087",
    textAlign: "center",
    maxWidth: 340,
  },
  btn: {
    backgroundColor: "#4F46E5",
    paddingHorizontal: 18,
    paddingVertical: 10,
    borderRadius: 10,
  },
  btnText: {
    color: "#FFFFFF",
    fontSize: 14,
    fontWeight: "600",
  },
});
