import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  CheckOutlined,
  CloseOutlined,
  CopyOutlined,
  DeleteOutlined,
  EditOutlined,
  FormOutlined,
  LogoutOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  RobotOutlined,
  UserOutlined,
} from "@ant-design/icons";
import { Avatar, Button, Modal } from "antd";
import { Link, NavLink, useParams } from "react-router-dom";
import type { ChatHistoryItem } from "@chat/types";
import {
  useDeleteConversation,
  useRenameConversation,
} from "@chat/hooks/useChat";
import { useMessageApi } from "@/app/context";
import styles from "./index.module.less";

interface SideBarProps {
  sidebarOpen: boolean;
  onToggleSidebar: () => void;
  onStartNewChat: () => void | Promise<void>;
  isCreatingConversation: boolean;
  history: ChatHistoryItem[];
  isHistoryLoading: boolean;
  generatingConversationId?: string;
  onDeleteCurrentConversation: () => void | Promise<void>;
}

const MAX_TITLE_LENGTH = 64;

export function SideBar({
  sidebarOpen,
  onToggleSidebar,
  onStartNewChat,
  isCreatingConversation,
  history,
  generatingConversationId,
  onDeleteCurrentConversation,
}: SideBarProps) {
  const { conversation_id } = useParams();
  const currentConversationId = useRef(conversation_id);
  const messageApi = useMessageApi();
  const renameConversation = useRenameConversation();
  const deleteConversation = useDeleteConversation((id) => {
    if (currentConversationId.current === id) {
      return onDeleteCurrentConversation();
    }
  });
  const [editingTitle, setEditingTitle] = useState<{
    id: string;
    value: string;
  } | null>(null);
  const [pendingDeletion, setPendingDeletion] =
    useState<ChatHistoryItem | null>(null);

  useEffect(() => {
    currentConversationId.current = conversation_id;
    return () => {
      currentConversationId.current = undefined;
    };
  }, [conversation_id]);

  async function saveTitle(
    event: FormEvent<HTMLFormElement>,
    item: ChatHistoryItem,
  ) {
    event.preventDefault();
    if (!editingTitle || renameConversation.isPending) return;

    const title = editingTitle.value.trim();
    if (!title) {
      messageApi.warning("标题不能为空");
      return;
    }
    if (Array.from(title).length > MAX_TITLE_LENGTH) {
      messageApi.warning(`标题不能超过 ${MAX_TITLE_LENGTH} 个字符`);
      return;
    }
    if (title === item.title) {
      setEditingTitle(null);
      return;
    }

    try {
      await renameConversation.mutateAsync({ id: item.id, title });
      setEditingTitle(null);
    } catch {
      // 请求出错时保留当前输入，交给 mutation 显示错误。
    }
  }

  async function confirmDeletion() {
    if (!pendingDeletion || deleteConversation.isPending) return;
    const { id } = pendingDeletion;
    if (generatingConversationId === id) {
      messageApi.warning("请停止生成后再删除对话");
      return;
    }
    try {
      await deleteConversation.mutateAsync(id);
      setPendingDeletion(null);
    } catch {
      // 保留弹窗以供重试，交给 mutation 显示错误。
    }
  }

  return (
    <aside
      id="chat-sidebar"
      className={`${styles.sidebar} ${sidebarOpen ? styles.sidebarOpen : ""}`}
      aria-label="对话侧边栏"
    >
      <div className={styles.sidebarHeader}>
        <div className={styles.sidebarBrand}>
          <span className={styles.logoMark} aria-hidden="true">
            <RobotOutlined />
          </span>
          <span>BlueChat</span>
        </div>
        <Button
          className={styles.sidebarToggle}
          type="text"
          icon={sidebarOpen ? <MenuFoldOutlined /> : <MenuUnfoldOutlined />}
          aria-controls="chat-sidebar"
          aria-expanded={sidebarOpen}
          aria-label={sidebarOpen ? "收起侧边栏" : "展开侧边栏"}
          title={sidebarOpen ? "收起侧边栏" : "展开侧边栏"}
          onClick={onToggleSidebar}
        />
      </div>

      <Button
        className={styles.newChatButton}
        icon={<FormOutlined />}
        disabled={isCreatingConversation}
        aria-label="新建对话"
        title="新建对话"
        onClick={() => void onStartNewChat()}
      >
        {sidebarOpen && <span>新对话</span>}
      </Button>

      <NavLink
        className={({ isActive }) =>
          `${styles.knowledgeBaseLink} ${isActive ? styles.knowledgeBaseLinkActive : ""}`
        }
        to="/knowledge-base"
        aria-label="知识库"
        title="知识库"
      >
        <CopyOutlined aria-hidden="true" />
        {sidebarOpen && <span>知识库</span>}
      </NavLink>

      <div className={styles.historySection}>
        <p className={styles.historyLabel}>最近</p>
        {/* isHistoryLoading && (
          <div className={styles.historyLoading}>
            <span>加载中...</span>
          </div>
        ) */}
        {history &&
          history.map((item) => (
            <div
              key={item.id}
              className={`${styles.historyItem} ${
                conversation_id === item.id ? styles.historyItemActive : ""
              }`}
              id={item.id}
            >
              {editingTitle?.id === item.id ? (
                <form
                  className={styles.historyEditor}
                  onSubmit={(event) => void saveTitle(event, item)}
                  onKeyDown={(event) => {
                    if (event.nativeEvent.isComposing) return;
                    if (event.key === "Escape" && !renameConversation.isPending) {
                      event.preventDefault();
                      setEditingTitle(null);
                    }
                  }}
                >
                  <input
                    className={styles.historyTitleInput}
                    value={editingTitle.value}
                    aria-label="对话标题"
                    readOnly={renameConversation.isPending}
                    autoFocus
                    onFocus={(event) => event.currentTarget.select()}
                    onChange={(event) =>
                      setEditingTitle({ id: item.id, value: event.target.value })
                    }
                  />
                  <button
                    className={styles.historyAction}
                    type="submit"
                    aria-label="保存标题"
                    title="保存标题"
                    disabled={renameConversation.isPending}
                  >
                    <CheckOutlined aria-hidden="true" />
                  </button>
                  <button
                    className={styles.historyAction}
                    type="button"
                    aria-label="取消编辑"
                    title="取消编辑"
                    disabled={renameConversation.isPending}
                    onClick={() => setEditingTitle(null)}
                  >
                    <CloseOutlined aria-hidden="true" />
                  </button>
                </form>
              ) : (
                <>
                  <Link
                    className={styles.historyLink}
                    to={`/chat/${item.id}`}
                    aria-current={conversation_id === item.id ? "page" : undefined}
                  >
                    <span title={item.title}>{item.title}</span>
                  </Link>
                  <div className={styles.historyActions}>
                    <button
                      className={styles.historyAction}
                      type="button"
                      aria-label="编辑标题"
                      title="编辑标题"
                      disabled={renameConversation.isPending}
                      onClick={() =>
                        setEditingTitle({ id: item.id, value: item.title })
                      }
                    >
                      <EditOutlined aria-hidden="true" />
                    </button>
                    <button
                      className={styles.historyAction}
                      type="button"
                      aria-label="删除记录"
                      title={
                        generatingConversationId === item.id
                          ? "请停止生成后再删除对话"
                          : "删除记录"
                      }
                      disabled={generatingConversationId === item.id}
                      onClick={() => setPendingDeletion(item)}
                    >
                      <DeleteOutlined aria-hidden="true" />
                    </button>
                  </div>
                </>
              )}
            </div>
          ))}
      </div>
      <Modal
        title="确认删除对话"
        open={Boolean(pendingDeletion)}
        okText="删除"
        cancelText="取消"
        okButtonProps={{ danger: true, autoInsertSpace: false }}
        cancelButtonProps={{
          autoInsertSpace: false,
          disabled: deleteConversation.isPending,
        }}
        confirmLoading={deleteConversation.isPending}
        onOk={() => void confirmDeletion()}
        onCancel={() => {
          if (!deleteConversation.isPending) setPendingDeletion(null);
        }}
      >
        <p className={styles.deletePrompt}>
          确定删除「{pendingDeletion?.title}」吗？删除后无法恢复。
        </p>
      </Modal>

      <div className={styles.sidebarFooter}>
        <div className={styles.sidebarProfile}>
          <Avatar
            className={styles.sidebarAvatar}
            size={30}
            icon={<UserOutlined />}
          />
          <span>我的账户</span>
        </div>
        <Link
          className={`${styles.sidebarFooterItem} ${styles.sidebarLogout}`}
          to="/auth/login"
          aria-label="退出登录"
          title="退出登录"
        >
          <LogoutOutlined />
          <span>退出登录</span>
        </Link>
      </div>
    </aside>
  );
}
