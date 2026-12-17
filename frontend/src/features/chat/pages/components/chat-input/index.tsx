import { useRef, type KeyboardEvent } from "react";
import {
  ArrowUpOutlined,
  CloseOutlined,
  PaperClipOutlined,
  StopOutlined,
} from "@ant-design/icons";
import { Button, Input } from "antd";
import type { DraftChatAttachment } from "@chat/types";
import styles from "./index.module.less";

interface ChatInputProps {
  input: string;
  loading: boolean;
  isUploading: boolean;
  isCreatingConversation: boolean;
  attachments: DraftChatAttachment[];
  onAddAttachments: (files: File[]) => void;
  onRemoveAttachment: (key: number) => void;
  onInputChange: (value: string) => void;
  onSubmit: () => void | Promise<void>;
  onStop: () => void | Promise<void>;
}

export function ChatInput({
  input,
  loading,
  isUploading,
  isCreatingConversation,
  attachments,
  onAddAttachments,
  onRemoveAttachment,
  onInputChange,
  onSubmit,
  onStop,
}: ChatInputProps) {
  const fileInput = useRef<HTMLInputElement>(null);
  const busy = loading || isUploading || isCreatingConversation;
  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (
      event.key === "Enter" &&
      !event.shiftKey &&
      !event.nativeEvent.isComposing
    ) {
      event.preventDefault();
      event.currentTarget.form?.requestSubmit();
    }
  };
  return (
    <div className={styles.composerArea}>
      <form
        className={styles.chatForm}
        onSubmit={(event) => {
          event.preventDefault();
          void onSubmit();
        }}
      >
        {attachments.length > 0 && (
          <ul className={styles.attachments} aria-label="待发送附件">
            {attachments.map(({ key, file }) => (
              <li className={styles.attachment} key={key}>
                <span className={styles.attachmentName} title={file.name}>
                  {file.name}
                </span>
                <Button
                  type="text"
                  size="small"
                  icon={<CloseOutlined />}
                  aria-label={`移除附件 ${file.name}`}
                  disabled={busy}
                  onClick={() => onRemoveAttachment(key)}
                />
              </li>
            ))}
          </ul>
        )}
        <Input.TextArea
          autoSize={{ minRows: 1, maxRows: 6 }}
          value={input}
          onChange={(e) => onInputChange(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="发送消息"
          disabled={busy}
          aria-label="输入聊天消息"
          variant="borderless"
        />
        <input
          ref={fileInput}
          type="file"
          multiple
          hidden
          disabled={busy}
          onChange={(event) => {
            const files = Array.from(event.currentTarget.files ?? []);
            event.currentTarget.value = "";
            if (files.length > 0) onAddAttachments(files);
          }}
        />
        <div className={styles.composerActions}>
          <Button
            className={styles.attachButton}
            type="text"
            icon={<PaperClipOutlined />}
            disabled={busy}
            onClick={() => fileInput.current?.click()}
            aria-label="添加附件"
            title="添加附件"
          />
          {isUploading ? (
            <span className={styles.uploadStatus} role="status">
              上传中…
            </span>
          ) : (
            <span className={styles.inputHint}>
              Enter 发送 · Shift + Enter 换行
            </span>
          )}
          <Button
            className={styles.sendButton}
            type="primary"
            htmlType={loading ? "button" : "submit"}
            icon={loading ? <StopOutlined /> : <ArrowUpOutlined />}
            disabled={!loading && (busy || !input.trim())}
            onClick={loading ? () => void onStop() : undefined}
            aria-label={loading ? "停止生成" : "发送消息"}
            title={loading ? "停止生成" : "发送消息"}
          />
        </div>
      </form>
      <p className={styles.disclaimer}>BlueChat 可能会出错，请核查重要信息。</p>
    </div>
  );
}
