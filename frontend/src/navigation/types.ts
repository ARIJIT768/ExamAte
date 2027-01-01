export type RootStackParamList = {
  Landing: undefined;
  Login: undefined;
  Register: undefined;
  Dashboard: undefined;
  Chat: { conversationId?: string; initialPrompt?: string; subjectId?: string } | undefined;
  MockExams: { subjectId?: string } | undefined;
  StudyStudio: { tab?: "notes" | "flashcards" | "check"; subjectId?: string } | undefined;
  Exports: undefined;
  Documents: undefined;
  Ingestion: undefined;
  SharedDocuments: undefined;
  Conversations: undefined;
  Academics: undefined;
  SubjectDetail: { subjectId: string; initialTab?: "syllabus" | "materials" | "practice" };
  UsageAndPlans: undefined;
  Profile: undefined;
  AdminConsole: undefined;
};

export type RouteName = keyof RootStackParamList;
