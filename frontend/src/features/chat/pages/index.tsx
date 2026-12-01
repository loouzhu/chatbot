import { PlusOutlined, RobotOutlined } from "@ant-design/icons";
import { Button } from "antd";
import { useNavigate, useParams } from "react-router-dom";
import {
  useChatStream,
  useInput,
  useStartNewChat,
  useGetAllChatHistory,
  useGetOneChatHistory,
} from "@chat/hooks/useChat";
import styles from "./index.module.less";
import { ChatWindow } from "@/features/chat/pages/components/chat-window";
import { ChatInput } from "./components/chat-input";
import { SideBar } from "./components/side-bar";

export function ChatPanel() {
  const { conversation_id } = useParams();
  const navigate = useNavigate();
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
        history={history}
        isHistoryLoading={isHistoryLoading}
        isCreatingConversation={isCreatingConversation || isPending}
        onStartNewChat={handleStartNewChat}
        generatingConversationId={activeConversationId}
        onDeleteCurrentConversation={() => {
          setInput("");
          return navigate("/chat", { replace: true, flushSync: true });
        }}
      />
      <section className={styles.mainPanel} aria-label="BlueChat 智能对话">
        <header className={styles.chatHeader}>
          <Button className={styles.headerTitle}>
            <RobotOutlined aria-hidden="true" />
            <span>BlueChat</span>
            <small>AI 助手</small>
          </Button>
          <Button
            className={styles.headerNewChat}
            icon={<PlusOutlined />}
            disabled={isCreatingConversation || isPending}
            aria-label="新建对话"
            title="新建对话"
            onClick={handleStartNewChat}
          >
            <span>新对话</span>
          </Button>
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
      </section>
    </main>
  );
}
