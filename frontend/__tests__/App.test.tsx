import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import { NavigationContainer } from "@react-navigation/native";
import { createNativeStackNavigator } from "@react-navigation/native-stack";
import { ThemeProvider } from "../src/context/ThemeContext";
import { ToastProvider } from "../src/context/ToastContext";
import { LandingScreen } from "../src/screens/LandingScreen";
import { DashboardScreen } from "../src/screens/DashboardScreen";
import { ChatScreen } from "../src/screens/ChatScreen";
import { MockExamsScreen } from "../src/screens/MockExamsScreen";
import { ExportsScreen } from "../src/screens/ExportsScreen";
import { DocumentsScreen } from "../src/screens/DocumentsScreen";
import { IngestionScreen } from "../src/screens/IngestionScreen";
import { UsageAndPlansScreen } from "../src/screens/UsageAndPlansScreen";
import { ToastBanner } from "../src/components/ToastBanner";
import { useToast } from "../src/context/ToastContext";
import { api, clearApiCache } from "../src/lib/api";

jest.mock("../src/context/AuthContext", () => ({
  useAuth: () => ({
    user: {
      id: "u1",
      email: "student@makaut.edu",
      full_name: "Aarav Sen",
      role: "student",
      is_email_verified: true,
      date_joined: "2026-01-01T00:00:00Z",
      profile: {
        id: "p1",
        university: "univ1",
        university_name: "MAKAUT",
        college: null,
        college_name: "Demo College",
        course: "c1",
        course_name: "B.Tech CSE",
        current_semester: "s4",
        semester_name: "Semester 4",
        semester_number: 4,
        enrollment_id: "1234",
        preferred_subject_ids: [],
        updated_at: "2026-01-01T00:00:00Z",
      },
    },
    loading: false,
    login: jest.fn(),
    register: jest.fn(),
    logout: jest.fn(),
    refreshProfile: jest.fn(),
  }),
}));

const TestStack = createNativeStackNavigator();

async function wrap(ui: React.ReactElement) {
  return await render(
    <ThemeProvider>
      <ToastProvider>
        <NavigationContainer>
          <TestStack.Navigator screenOptions={{ headerShown: false }}>
            <TestStack.Screen name="TestScreen">{() => ui}</TestStack.Screen>
          </TestStack.Navigator>
        </NavigationContainer>
      </ToastProvider>
    </ThemeProvider>
  );
}

describe("ExamAte React Native Screens", () => {
  beforeEach(() => {
    jest.restoreAllMocks();
    jest.clearAllMocks();
    clearApiCache();
    jest.spyOn(api, "getUsageSummary").mockResolvedValue({
      account: {
        id: "ua1",
        plan_tier: "free",
        monthly_credits_limit: 500,
        credits_used: 40,
        credits_reserved: 0,
        credits_remaining: 460,
        ocr_pages_limit: 40,
        ocr_pages_used: 2,
        ocr_pages_remaining: 38,
        exports_limit: 10,
        exports_used: 1,
        exports_remaining: 9,
        storage_limit_bytes: 50000000,
        period_start: "2026-12-01",
        updated_at: "2026-12-28T00:00:00Z",
      },
      credit_weights: { chat: 1 },
      recent_entries: [],
    });
  });

  it("renders editorial LandingScreen and switches preview tabs", async () => {
    await wrap(<LandingScreen />);
    expect(
      screen.getByText(/Study from your own syllabus, class notes, and past papers/i)
    ).toBeTruthy();

    await fireEvent.press(screen.getByText("Mock Exams"));
    expect(
      screen.getByText(/Full question papers matching your syllabus pattern/i)
    ).toBeTruthy();
  });

  it("renders DashboardScreen counters and shortcuts", async () => {
    jest.spyOn(api, "getDocuments").mockResolvedValue([]);
    jest.spyOn(api, "getConversations").mockResolvedValue([]);
    jest.spyOn(api, "getSubjects").mockResolvedValue([]);

    await wrap(<DashboardScreen />);

    await waitFor(() => {
      expect(screen.getByText("Good to see you, Aarav")).toBeTruthy();
      expect(screen.getByText("Monthly Study Points Left")).toBeTruthy();
    });
  });

  it("renders DocumentsScreen list and status badge", async () => {
    jest.spyOn(api, "getDocuments").mockResolvedValue([
      {
        id: "d1",
        owner: "u1",
        owner_email: "student@makaut.edu",
        owner_name: "Aarav Sen",
        is_owner: true,
        original_filename: "DAA_Notes.pdf",
        file_size: 204800,
        file_type: "pdf",
        document_category: "notes",
        upload_timestamp: "2026-12-28T00:00:00Z",
        course: "c1",
        course_name: "B.Tech CSE",
        semester: "s4",
        semester_name: "Semester 4",
        subject: "sub1",
        subject_name: "Algorithms",
        subject_code: "PCC-CS404",
        description: "Shortest paths",
        processing_status: "completed",
        processing_progress: 100,
        extraction_status: "done",
        page_count: 14,
        chunk_count: 28,
        processing_error: "",
        visibility: "private",
        group_share_approved: false,
        shared_with_count: 0,
        updated_at: "2026-12-28T00:00:00Z",
      },
    ]);

    await wrap(<DocumentsScreen />);

    await waitFor(() => {
      expect(screen.getByText("DAA_Notes.pdf")).toBeTruthy();
      expect(screen.getByText("Ready")).toBeTruthy();
    });
  });

  it("renders ChatScreen with citations and plain grounding status", async () => {
    jest.spyOn(api, "getConversations").mockResolvedValue([
      {
        id: "conv1",
        title: "Algorithms Prep",
        subject: "sub1",
        subject_name: "Algorithms",
        subject_code: "PCC-CS404",
        selected_document_ids: [],
        message_count: 2,
        last_message_preview: "Dijkstra greedy relaxation",
        created_at: "2026-12-28T00:00:00Z",
        updated_at: "2026-12-28T00:00:00Z",
      },
    ]);
    jest.spyOn(api, "getSubjects").mockResolvedValue([]);
    jest.spyOn(api, "getDocuments").mockResolvedValue([]);
    jest.spyOn(api, "getSharedDocuments").mockResolvedValue([]);
    jest.spyOn(api, "getMessages").mockResolvedValue([
      {
        id: "m1",
        conversation: "conv1",
        sender: "assistant",
        content: "Dijkstra uses a min-priority queue for non-negative edge weights.",
        mode: "short_5",
        ai_model: "gemini",
        has_sufficient_context: true,
        grounding_status: "grounded",
        sources: [
          {
            document_name: "DAA_Notes.pdf",
            page_number: 12,
            chunk_index: 3,
            relevance_score: 0.91,
            snippet: "Priority queue relaxation",
          },
        ],
        created_at: "2026-12-28T00:00:00Z",
      },
    ]);

    await wrap(<ChatScreen />);

    await waitFor(() => {
      expect(screen.getByText("From your notes")).toBeTruthy();
      expect(screen.getByText(/DAA_Notes\.pdf · p\.12/i)).toBeTruthy();
    });

    // Tapping citation pill opens SourceDetailModal with excerpt
    await fireEvent.press(screen.getByText(/DAA_Notes\.pdf · p\.12/i));
    await waitFor(() => {
      expect(screen.getByText("Source Reference")).toBeTruthy();
      expect(screen.getByText("Priority queue relaxation")).toBeTruthy();
    });
    await fireEvent.press(screen.getByLabelText("Close source reference"));

    // Open specialized answer-mode dropdown and switch to 10-Mark Exam Answer
    await fireEvent.press(screen.getByText("Balanced Answer"));
    await waitFor(() => {
      expect(screen.getByText("10-Mark Exam Answer")).toBeTruthy();
    });
    await fireEvent.press(screen.getByText("10-Mark Exam Answer"));
    expect(screen.getByText("10-Mark Exam Answer")).toBeTruthy();
  });

  it("renders MockExamsScreen and toggles model answers", async () => {
    jest.spyOn(api, "getSubjects").mockResolvedValue([]);
    jest.spyOn(api, "getExamPatterns").mockResolvedValue([]);
    jest.spyOn(api, "getQuestionPapers").mockResolvedValue([
      {
        id: "qp1",
        subject: "sub1",
        subject_name: "Algorithms",
        subject_code: "PCC-CS404",
        exam_pattern: null,
        title: "End-Sem Algorithms Mock",
        blueprint_id: "bp1",
        duration_minutes: 180,
        maximum_marks: 70,
        difficulty: "university",
        source_grounded: true,
        grounding_status: "grounded",
        validation_report: {},
        ai_model: "gemini",
        items: [
          {
            id: "i1",
            section_index: 0,
            section_name: "Group A",
            section_instructions: "Answer all",
            required_attempts: 1,
            question_number: "1",
            question_text: "State optimal substructure.",
            question_type: "short",
            marks: 2,
            unit_number: 3,
            unit_title: "Dynamic Programming",
            difficulty: "medium",
            options: [],
            correct_answer: "An optimal solution contains optimal sub-solutions.",
            marking_rubric: ["Define subproblem optimality"],
            source_chunk_ids: [],
          },
        ],
        created_at: "2026-12-28T00:00:00Z",
      },
    ]);

    await wrap(<MockExamsScreen />);

    await waitFor(() => {
      expect(screen.getByText("State optimal substructure.")).toBeTruthy();
    });

    await fireEvent.press(screen.getByText("Show Model Answers"));
    expect(
      screen.getByText("An optimal solution contains optimal sub-solutions.")
    ).toBeTruthy();
  });

  it("renders ExportsScreen inline creator, empty quick links, and creates a PDF", async () => {
    jest
      .spyOn(api, "getExports")
      .mockResolvedValueOnce([])
      .mockResolvedValueOnce([
        {
          id: "ex1",
          export_type: "question_paper",
          question_paper: "qp1",
          generated_note: null,
          title: "Algorithms Mock Paper",
          template_version: "v1",
          status: "completed",
          file_size: 40960,
          download_count: 0,
          error_message: "",
          expires_at: null,
          created_at: "2026-12-28T00:00:00Z",
          completed_at: "2026-12-28T00:01:00Z",
        },
      ]);
    jest.spyOn(api, "getQuestionPapers").mockResolvedValue([
      {
        id: "qp1",
        subject: "sub1",
        subject_name: "Algorithms",
        subject_code: "PCC-CS404",
        exam_pattern: "pat1",
        title: "Algorithms Mock Paper",
        blueprint_id: "bp1",
        duration_minutes: 180,
        maximum_marks: 70,
        difficulty: "university",
        source_grounded: true,
        grounding_status: "grounded",
        validation_report: {},
        ai_model: "test",
        items: [],
        created_at: "2026-12-28T00:00:00Z",
      },
    ]);
    jest.spyOn(api, "getNotes").mockResolvedValue([]);
    const createExportSpy = jest.spyOn(api, "createExport").mockResolvedValue({
      id: "ex1",
      export_type: "question_paper",
      question_paper: "qp1",
      generated_note: null,
      title: "Algorithms Mock Paper",
      template_version: "v1",
      status: "completed",
      file_size: 40960,
      download_count: 0,
      error_message: "",
      expires_at: null,
      created_at: "2026-12-28T00:00:00Z",
      completed_at: "2026-12-28T00:01:00Z",
    });

    await wrap(<ExportsScreen />);

    await waitFor(() => {
      expect(screen.getByText("No printable downloads yet")).toBeTruthy();
    });

    await fireEvent.press(screen.getByText("Create Printable PDF"));

    await waitFor(() => {
      expect(createExportSpy).toHaveBeenCalledWith({
        export_type: "question_paper",
        question_paper: "qp1",
        generated_note: null,
        title: undefined,
      });
    });

    await waitFor(() => {
      expect(screen.getByText("Download PDF")).toBeTruthy();
    });
  });

  it("renders UsageAndPlansScreen with plain language labels and plans", async () => {
    jest.spyOn(api, "getPlans").mockResolvedValue([
      {
        id: "pl1",
        slug: "plus",
        name: "ExamAte Plus",
        plan_tier: "plus",
        price_inr: 149,
        billing_cycle: "month",
        monthly_credits: 2000,
        ocr_pages_limit: 200,
        exports_limit: 50,
        storage_limit_mb: 500,
        features: ["Priority mock paper generation"],
      },
    ]);

    await wrap(<UsageAndPlansScreen />);

    await waitFor(() => {
      expect(screen.getByText("460 / 500")).toBeTruthy();
      expect(screen.getByText("ExamAte Plus")).toBeTruthy();
    });
  });

  it("renders IngestionScreen converter list and stats", async () => {
    jest.spyOn(api, "getIngestionDocuments").mockResolvedValue([
      {
        id: "ing1",
        title: "Open Engineering Notes",
        original_filename: "notes.pdf",
        source_type: "upload",
        source_url: "",
        publisher_or_owner: "",
        license_name: "CC-BY-4.0",
        license_url: "",
        rights_status: "approved",
        visibility: "private",
        document_category: "reference",
        file_size: 20480,
        content_sha256: "abc123",
        page_count: 5,
        chunk_count: 8,
        current_version: 1,
        processing_status: "completed",
        ingestion_stage: "COMPLETED",
        processing_progress: 100,
        processing_error: "",
        latest_version: {
          id: "v1",
          version_number: 1,
          source_sha256: "abc123",
          docling_version: "2.159.2",
          pipeline_version: "docling-2-v1",
          profile: "balanced",
          status: "completed",
          source_file_retained: true,
          page_count: 5,
          extracted_char_count: 4200,
          table_count: 1,
          picture_count: 2,
          chunk_count: 8,
          warnings: [],
          stats: {},
          created_at: "2027-01-01T00:00:00Z",
        },
        latest_job: null,
        upload_timestamp: "2027-01-01T00:00:00Z",
        updated_at: "2027-01-01T00:00:00Z",
      },
    ]);

    await wrap(<IngestionScreen />);
    await waitFor(() => {
      expect(screen.getByText("PDF Ingestion & Conversion")).toBeTruthy();
      expect(screen.getByText("Open Engineering Notes")).toBeTruthy();
      expect(screen.getByText("Pages: 5")).toBeTruthy();
      expect(screen.getByText("Chunks: 8")).toBeTruthy();
    });
  });

  it("keeps error notifications visible until explicitly dismissed", async () => {
    const TriggerError = () => {
      const { showToast } = useToast();
      return (
        <>
          <ToastBanner />
          <React.Fragment>
            {(() => {
              const { AppButton } = require("../src/components/ui");
              return (
                <AppButton
                  title="Trigger Error"
                  onPress={() => showToast("Network upload failed", "error")}
                />
              );
            })()}
          </React.Fragment>
        </>
      );
    };

    await wrap(<TriggerError />);
    await fireEvent.press(screen.getByLabelText("Trigger Error"));
    expect(screen.getByText("Network upload failed")).toBeTruthy();
    await fireEvent.press(screen.getByLabelText("Dismiss notification"));
    expect(screen.queryByText("Network upload failed")).toBeNull();
  });

  it("deduplicates concurrent GET calls and invalidates cache on mutation", async () => {
    const fetchMock = jest
      .spyOn(globalThis, "fetch")
      .mockImplementation(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/documents/") && !url.includes("shared")) {
        return {
          ok: true,
          status: 200,
          text: async () => JSON.stringify([]),
        } as unknown as Response;
      }
      return {
        ok: true,
        status: 204,
        text: async () => "",
      } as unknown as Response;
    });

    const [a, b] = await Promise.all([api.getDocuments(), api.getDocuments()]);
    expect(a).toEqual([]);
    expect(b).toEqual([]);
    expect(fetchMock).toHaveBeenCalledTimes(1);

    // Subsequent read hits TTL cache
    await api.getDocuments();
    expect(fetchMock).toHaveBeenCalledTimes(1);

    // Mutation invalidates /documents/ cache
    await api.deleteDocument("d1");
    await api.getDocuments();
    expect(fetchMock).toHaveBeenCalledTimes(3);

    fetchMock.mockRestore();
  });

  it("handles AI Tutor send failure with Retry recovery without leaving orphaned messages", async () => {
    jest.spyOn(api, "getConversations").mockResolvedValue([
      {
        id: "conv1",
        title: "DAA Prep",
        subject: null,
        subject_name: null,
        subject_code: null,
        selected_document_ids: [],
        message_count: 0,
        last_message_preview: "",
        created_at: "2026-12-28T00:00:00Z",
        updated_at: "2026-12-28T00:00:00Z",
      },
    ]);
    jest.spyOn(api, "getSubjects").mockResolvedValue([]);
    jest.spyOn(api, "getDocuments").mockResolvedValue([]);
    jest.spyOn(api, "getSharedDocuments").mockResolvedValue([]);
    jest.spyOn(api, "getMessages").mockResolvedValue([]);

    const streamSpy = jest
      .spyOn(api, "streamMessage")
      .mockRejectedValueOnce(new Error("Temporary provider busy"))
      .mockImplementationOnce(async (_convId, _payload, handlers) => {
        handlers.onToken("BFS uses a queue.");
        handlers.onDone({
          user_message: {
            id: "u-msg-1",
            conversation: "conv1",
            sender: "user",
            content: "Explain BFS",
            mode: "normal",
            ai_model: "",
            has_sufficient_context: true,
            sources: [],
            created_at: "2026-12-28T00:00:01Z",
          },
          assistant_message: {
            id: "a-msg-1",
            conversation: "conv1",
            sender: "assistant",
            content: "BFS uses a queue.",
            mode: "normal",
            ai_model: "gemini",
            has_sufficient_context: true,
            sources: [],
            created_at: "2026-12-28T00:00:02Z",
          },
        });
      });

    await wrap(<ChatScreen />);

    await waitFor(() => {
      expect(screen.getByPlaceholderText(/Ask anything from your notes/i)).toBeTruthy();
    });

    await fireEvent.changeText(
      screen.getByPlaceholderText(/Ask anything from your notes/i),
      "Explain BFS"
    );
    await fireEvent.press(screen.getByLabelText("Send question"));

    await waitFor(() => {
      expect(screen.getByText("Temporary provider busy")).toBeTruthy();
      expect(screen.getByLabelText("Retry sending message")).toBeTruthy();
    });

    await fireEvent.press(screen.getByLabelText("Retry sending message"));

    await waitFor(() => {
      expect(screen.getByText("BFS uses a queue.")).toBeTruthy();
      expect(screen.queryByLabelText("Retry sending message")).toBeNull();
    });
    expect(streamSpy).toHaveBeenCalledTimes(2);
  });
});
