import { useEffect, useRef, useState, type ComponentProps } from "react";
import {
  // BulbOutlined,
  CheckOutlined,
  // CodeOutlined,
  CopyOutlined,
  // EditOutlined,
  ReloadOutlined,
  RobotOutlined,
  ThunderboltOutlined,
} from "@ant-design/icons";
import ReactMarkdown, { type Components, type ExtraProps } from "react-markdown";
import remarkGfm from "remark-gfm";
import { Button } from "antd";
import type { ChatMessage } from "@chat/types";
import styles from "./index.module.less";
import rehypeHighlight from "rehype-highlight";

interface ChatWindowProps {
  messages: ChatMessage[];
  loading: boolean;
}

function ReplyCodeBlock({
  node,
  children,
  ...props
}: ComponentProps<"pre"> & ExtraProps) {
  const pre = useRef<HTMLPreElement>(null);
  const [copyStatus, setCopyStatus] = useState<"idle" | "copied" | "failed">(
    "idle",
  );
  const code = node?.children[0];
  const classes = code?.type === "element" ? code.properties.className : null;
  const language = Array.isArray(classes)
    ? classes
        .map(String)
        .find((name) => name.startsWith("language-"))
        ?.slice("language-".length)
    : undefined;

  useEffect(() => {
    if (copyStatus === "idle") return;
    const timer = window.setTimeout(() => setCopyStatus("idle"), 1600);
    return () => window.clearTimeout(timer);
  }, [copyStatus]);

  async function copyCode() {
    const content = pre.current?.textContent;
    if (!content) return;
    try {
      await navigator.clipboard.writeText(content);
      setCopyStatus("copied");
    } catch {
      setCopyStatus("failed");
    }
  }

  return (
    <div className={styles.replyCodeBlock}>
      <div className={styles.replyCodeHeader}>
        <span>{language || "纯文本"}</span>
        <button
          className={styles.replyCodeCopy}
          type="button"
          onClick={() => void copyCode()}
        >
          {copyStatus === "copied" ? <CheckOutlined /> : <CopyOutlined />}
          {copyStatus === "copied"
            ? "已复制"
            : copyStatus === "failed"
              ? "复制失败"
              : "复制代码"}
        </button>
      </div>
      <pre {...props} ref={pre} tabIndex={0}>
        {children}
      </pre>
    </div>
  );
}

const replyMarkdownComponents: Components = {
  pre: ReplyCodeBlock,
  table: ({ children }) => (
    <div
      className={styles.replyTable}
      role="region"
      aria-label="表格"
      tabIndex={0}
    >
      <table>{children}</table>
    </div>
  ),
};

// const promptSuggestions = [
//   {
//     icon: BulbOutlined,
//     label: "帮我梳理一个复杂问题",
//     prompt: "请帮我梳理这个问题的思路：",
//   },
//   {
//     icon: EditOutlined,
//     label: "润色一段中文文案",
//     prompt: "请帮我润色下面这段文字：",
//   },
//   {
//     icon: CodeOutlined,
//     label: "解释或优化一段代码",
//     prompt: "请解释并优化下面这段代码：",
//   },
//   {
//     icon: ThunderboltOutlined,
//     label: "生成一个创意方案",
//     prompt: "请为我生成一个创意方案，主题是：",
//   },
// ];

export function ChatWindow({ messages, loading }: ChatWindowProps) {
  const [copiedIndex, setCopiedIndex] = useState<number | null>(null);

  const copyMessage = async (text: string, index: number) => {
    await navigator.clipboard.writeText(text);
    setCopiedIndex(index);
    window.setTimeout(() => setCopiedIndex(null), 1600);
  };

  return (
    <div className={styles.chatWindow} aria-live="polite">
      <div className={styles.messageColumn}>
        {messages.length === 0 && !loading && (
          <div className={styles.emptyState}>
            <span className={styles.emptyLogo} aria-hidden="true">
              <ThunderboltOutlined />
            </span>
            <h1>今天想聊些什么？</h1>
            <p>我可以帮你分析问题、处理文字、编写代码或寻找灵感。</p>
            {/* <div className={styles.promptGrid}>
              {promptSuggestions.map(({ icon: Icon, label, prompt }) => (
                <Button key={label} onClick={() => onPromptSelect(prompt)}>
                  <Icon aria-hidden="true" />
                  <span>{label}</span>
                </Button>
              ))}
            </div> */}
          </div>
        )}

        {messages.map((message, index) => {
          const isAssistant = message.role === "assistant";
          const waitingForContent =
            message.status === "created" && !message.content;
          const failed = message.status === "failed";

          return (
            <article
              key={`${message.role}-${index}`}
              className={`${styles.messageRow} ${styles[message.role]}`}
            >
              <div className={styles.messageAvatar} aria-hidden="true">
                {message.role === "user" ? (
                  <span>你</span>
                ) : message.role === "error" ? (
                  <span>!</span>
                ) : (
                  <RobotOutlined />
                )}
              </div>
              <div className={styles.messageBody}>
                <p className={styles.messageAuthor}>
                  {message.role === "user"
                    ? "你"
                    : message.role === "error"
                      ? "系统提示"
                      : "BlueChat"}
                </p>
                <div className={styles.messageContent}>
                  {waitingForContent ? (
                    <div
                      className={styles.loadingIndicator}
                      aria-label="AI 正在生成回答"
                    >
                      <i />
                      <i />
                      <i />
                    </div>
                  ) : (
                    <div
                      className={
                        isAssistant ? styles.assistantMessage : styles.message
                      }
                    >
                      <ReactMarkdown
                        remarkPlugins={[remarkGfm]}
                        rehypePlugins={[rehypeHighlight]}
                        components={
                          isAssistant ? replyMarkdownComponents : undefined
                        }
                      >
                        {message.content}
                      </ReactMarkdown>
                    </div>
                  )}
                  {failed && (
                    <Button
                      className={styles.retryButton}
                      type="text"
                      size="small"
                      icon={<ReloadOutlined />}
                      title="重试"
                      aria-label="重试生成回答"
                    >
                      重试
                    </Button>
                  )}
                </div>
                {message.error_message && (
                  <div className={styles.errorMessage}>
                    {message.error_message}
                  </div>
                )}
                {isAssistant && message.content && (
                  <Button
                    className={styles.copyButton}
                    type="text"
                    icon={
                      copiedIndex === index ? (
                        <CheckOutlined />
                      ) : (
                        <CopyOutlined />
                      )
                    }
                    title="复制回答"
                    aria-label="复制回答"
                    onClick={() => void copyMessage(message.content, index)}
                  >
                    {copiedIndex === index ? "已复制" : "复制"}
                  </Button>
                )}
              </div>
            </article>
          );
        })}

        {loading && (
          <article className={`${styles.messageRow} ${styles.bot}`}>
            <div className={styles.messageAvatar} aria-hidden="true">
              <RobotOutlined />
            </div>
            <div className={styles.messageBody}>
              <p className={styles.messageAuthor}>BlueChat</p>
              <div className={styles.loadingIndicator} aria-label="AI 正在思考">
                <i />
                <i />
                <i />
              </div>
            </div>
          </article>
        )}
      </div>
    </div>
  );
}
