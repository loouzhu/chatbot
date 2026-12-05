import { RobotOutlined } from "@ant-design/icons";
import { useNavigate, useParams } from "react-router-dom";
import {
  useChatStream,
  useInput,
  useSidebar,
  useStartNewChat,
  useGetAllChatHistory,
  useGetOneChatHistory,
} from "@chat/hooks/useChat";
import styles from "./index.module.less";
import { ChatWindow } from "@/features/chat/pages/components/chat-window";
import { ChatInput } from "./components/chat-input";
import { SideBar } from "./components/side-bar";
import { KnowledgeBasePage } from "@/features/knowledge-base/pages";

interface ChatPanelProps {
  view?: "chat" | "knowledge-base";
}

export function ChatPanel({ view = "chat" }: ChatPanelProps) {
  const { conversation_id } = useParams();
  const navigate = useNavigate();
  const { sidebarOpen, setSidebarOpen } = useSidebar();
  const { input, setInput } = useInput();
  const {
    sendStreamMessage,
    stopGenerateMessage,
    isPending,
    activeConversationId,
  } = useChatStream();
  const { mutateAsync: startNewChat, isPending: isCreatingConversation } =
    useStartNewChat();
  const { data: history = [], isLoading: isHistoryLoading } =
    useGetAllChatHistory();
  const { data: conversationData, isPending: isOneChatHistoryLoading } =
    useGetOneChatHistory(conversation_id || "");

  const handleSubmit = async () => {
    const content = input.trim();
    if (!content || isPending || isCreatingConversation) return;

    let targetConversationId = conversation_id;
    if (!targetConversationId) {
      const newConversation = await startNewChat();
      targetConversationId = newConversation.id;
    }
    setInput("");
    await sendStreamMessage({
      content,
      conversation_id: targetConversationId,
    });
  };

  const handleStartNewChat = async () => {
    if (isPending || isCreatingConversation) return;
    await startNewChat();
    setInput("");

  };

  return (
    <main className={styles.chatPage}>
      <SideBar
        sidebarOpen={sidebarOpen}
        onToggleSidebar={() => setSidebarOpen((open) => !open)}
        onStartNewChat={handleStartNewChat}
        isCreatingConversation={isCreatingConversation || isPending}
        history={history}
        isHistoryLoading={isHistoryLoading}
        generatingConversationId={activeConversationId}
        onDeleteCurrentConversation={() => {
          setInput("");
          return navigate("/chat", { replace: true, flushSync: true });
        }}
      />
      <section
        className={styles.mainPanel}
        aria-label={view === "knowledge-base" ? "知识库" : "BlueChat 智能对话"}
      >
        {view === "knowledge-base" ? (
          <KnowledgeBasePage />
        ) : (
          <>
            <header className={styles.chatHeader}>
              <div className={styles.headerLeading}>
                <div className={styles.headerTitle}>
                  <RobotOutlined aria-hidden="true" />
                  <span>BlueChat</span>
                  <small>AI 助手</small>
                </div>
              </div>
            </header>

            <ChatWindow
              messages={conversationData?.messages ?? []}
              loading={Boolean(conversation_id) && isOneChatHistoryLoading}
            />
            <ChatInput
              input={input}
              loading={isPending}
              onInputChange={setInput}
              onSubmit={handleSubmit}
              onStop={stopGenerateMessage}
            />
          </>
        )}
      </section>
    </main>
  );
}
