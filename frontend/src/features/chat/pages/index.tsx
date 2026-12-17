import { RobotOutlined } from "@ant-design/icons";
import { useLayoutEffect, useRef, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { useMessageApi } from "@/app/context";
import { chatApi } from "@chat/api/chatApi";
import {
  useChatStream,
  useInput,
  useSidebar,
  useStartNewChat,
  useGetAllChatHistory,
  useGetOneChatHistory,
} from "@chat/hooks/useChat";
import type { DraftChatAttachment } from "@chat/types";
import { getErrorMessage } from "@shared/utils/request";
import styles from "./index.module.less";
import { ChatWindow } from "@/features/chat/pages/components/chat-window";
import { ChatInput } from "./components/chat-input";
import { SideBar } from "./components/side-bar";
import { KnowledgeBasePage } from "@/features/knowledge-base/page";

interface ChatPanelProps {
  view?: "chat" | "knowledge-base";
}

const supportedAttachmentExtension = /\.(?:pdf|docx?|txt)$/i;

export function ChatPanel({ view = "chat" }: ChatPanelProps) {
  const { conversation_id } = useParams();
  const { key: locationKey } = useLocation();
  const navigate = useNavigate();
  const messageApi = useMessageApi();
  const { sidebarOpen, setSidebarOpen } = useSidebar();
  const { input, setInput } = useInput();
  const nextAttachmentKey = useRef(0);
  const activeSubmission = useRef<AbortController | null>(null);
  const [uploadingSubmission, setUploadingSubmission] =
    useState<AbortController | null>(null);
  const [attachmentDraft, setAttachmentDraft] = useState<{
    conversationId: string | undefined;
    attachments: DraftChatAttachment[];
  } | null>(null);
  const attachments =
    attachmentDraft && attachmentDraft.conversationId === conversation_id
      ? attachmentDraft.attachments
      : [];
  const isUploading = Boolean(
    uploadingSubmission && !uploadingSubmission.signal.aborted,
  );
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

  useLayoutEffect(() => {
    return () => {
      activeSubmission.current?.abort();
      activeSubmission.current = null;
    };
  }, [locationKey]);

  const addAttachments = (files: File[]) => {
    const added = files.map((file) => ({
      key: nextAttachmentKey.current++,
      file,
    }));
    setAttachmentDraft({
      conversationId: conversation_id,
      attachments: [...attachments, ...added],
    });
  };

  const removeAttachment = (key: number) => {
    setAttachmentDraft({
      conversationId: conversation_id,
      attachments: attachments.filter((attachment) => attachment.key !== key),
    });
  };

  const handleSubmit = async () => {
    const content = input.trim();
    if (
      !content ||
      isPending ||
      isCreatingConversation ||
      activeSubmission.current
    ) {
      return;
    }

    const unsupported = attachments.find(
      ({ file }) => !supportedAttachmentExtension.test(file.name),
    );
    if (unsupported) {
      messageApi.error(
        `不支持文件「${unsupported.file.name}」，请选择 PDF、DOC、DOCX 或 TXT 文件`,
      );
      return;
    }

    const submission = new AbortController();
    activeSubmission.current = submission;
    let targetConversationId = conversation_id;
    const draftAttachments = [...attachments];
    try {
      targetConversationId ??= (await startNewChat()).id;
      if (submission.signal.aborted) return;

      const attachmentIds: string[] = [];
      if (draftAttachments.length > 0) {
        setUploadingSubmission(submission);
        try {
          for (const [index, attachment] of draftAttachments.entries()) {
            if (submission.signal.aborted) return;
            if (attachment.uploadedId) {
              attachmentIds.push(attachment.uploadedId);
              continue;
            }
            const uploaded = await chatApi.uploadAttachment(
              targetConversationId,
              attachment.file,
              submission.signal,
            );
            draftAttachments[index] = { ...attachment, uploadedId: uploaded.id };
            attachmentIds.push(uploaded.id);
          }
        } catch (error) {
          if (submission.signal.aborted) return;
          setAttachmentDraft({
            conversationId: targetConversationId,
            attachments: draftAttachments,
          });
          messageApi.error(getErrorMessage(error));
          if (!conversation_id) navigate(`/chat/${targetConversationId}`);
          return;
        } finally {
          setUploadingSubmission((current) =>
            current === submission ? null : current,
          );
        }
      }

      if (submission.signal.aborted) return;
      setInput("");
      setAttachmentDraft(null);
      if (!conversation_id) navigate(`/chat/${targetConversationId}`);
      await sendStreamMessage({
        content,
        conversation_id: targetConversationId,
        attachment_ids: attachmentIds.length > 0 ? attachmentIds : undefined,
      });
    } catch {
      // 创建会话和流式发送的错误由各自的 mutation 展示。
    } finally {
      if (activeSubmission.current === submission) activeSubmission.current = null;
    }
  };

  const handleStartNewChat = async () => {
    if (isPending || isCreatingConversation || activeSubmission.current) return;
    try {
      const newConversation = await startNewChat();
      setInput("");
      setAttachmentDraft(null);
      navigate(`/chat/${newConversation.id}`);
    } catch {
      // 创建失败时保留当前草稿。
    }
  };

  return (
    <main className={styles.chatPage}>
      <SideBar
        sidebarOpen={sidebarOpen}
        onToggleSidebar={() => setSidebarOpen((open) => !open)}
        onStartNewChat={handleStartNewChat}
        isCreatingConversation={isCreatingConversation || isPending || isUploading}
        history={history}
        isHistoryLoading={isHistoryLoading}
        generatingConversationId={activeConversationId}
        onDeleteCurrentConversation={() => {
          setInput("");
          setAttachmentDraft(null);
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
              isUploading={isUploading}
              isCreatingConversation={isCreatingConversation}
              attachments={attachments}
              onAddAttachments={addAttachments}
              onRemoveAttachment={removeAttachment}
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
