export type RootStackParamList = {
  Landing: undefined;
  Login: undefined;
  Register: undefined;
  Dashboard: undefined;
  Chat: { conversationId?: string; initialPrompt?: string } | undefined;
  MockExams: undefined;
  StudyStudio: undefined;
  Exports: undefined;
  Documents: undefined;
  Ingestion: undefined;
  SharedDocuments: undefined;
  Conversations: undefined;
  Academics: undefined;
  UsageAndPlans: undefined;
  Profile: undefined;
  AdminConsole: undefined;
};

export type RouteName = keyof RootStackParamList;
