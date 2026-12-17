import { API_BASE_URL, readApiError, request } from "@shared/utils/request";
import type {
  ChatAttachment,
  SendMessageRequest,
  StartNewChatResponse,
  ChatHistoryItem,
  Conversation,
  StreamResponse,
} from "../types";

export const chatApi = {
  async uploadAttachment(
    conversationId: string,
    file: File,
    signal?: AbortSignal,
  ): Promise<ChatAttachment> {
    const body = new FormData();
    body.append("file", file);
    return request(
      `/conversation/${encodeURIComponent(conversationId)}/attachment`,
      { method: "POST", auth: true, body, signal },
    );
  },

  // 发送流式消息
  async sendStreamMessage(
    request: SendMessageRequest,
    onEvent: (event: StreamResponse) => void,
    signal?: AbortSignal,
  ): Promise<void> {
    const token = window.localStorage.getItem("token");
    const headers = new Headers({
      "Content-Type": "application/json",
    });
    if (token) headers.set("Authorization", `Bearer ${token}`);
    const response = await fetch(
      `${API_BASE_URL}/conversation/${encodeURIComponent(request.conversation_id)}/message`,
      {
        method: "POST",
        credentials: "include",
        headers,
        body: JSON.stringify({
          content: request.content,
          attachment_ids: request.attachment_ids,
        }),
        signal,
      },
    );

    if (!response.ok) {
      throw await readApiError(response);
    }

    if (!response.body) {
      throw new Error("浏览器不支持流式响应");
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      buffer += decoder.decode(value, {
        stream: !done,
      });
      const events = buffer.split("\n\n");
      buffer = events.pop() ?? "";
      for (const rawEvent of events) {
        const dataLine = rawEvent
          .split("\n")
          .find((line) => line.startsWith("data:"));
        if (!dataLine) continue;
        const json = dataLine.slice(5).trim();
        const event = JSON.parse(json) as StreamResponse;
        onEvent(event);
      }

      if (done) break;
    }
  },

  // 开始新对话
  async startNewChat(): Promise<StartNewChatResponse> {
    return request<StartNewChatResponse>("/conversation", {
      method: "POST",
      auth: true,
    });
  },

  // 显示对话历史记录
  async getAllChatHistory(): Promise<ChatHistoryItem[]> {
    return request("/conversation", {
      method: "GET",
      auth: true,
    });
  },

  // 获取单条对话历史记录消息
  async getOneChatHistory(
    conversationId: string,
    signal?: AbortSignal,
  ): Promise<Conversation> {
    return request(`/conversation/${encodeURIComponent(conversationId)}`, {
      method: "GET",
      auth: true,
      signal,
    });
  },

  async renameConversation(conversationId: string, title: string) {
    return request<void>(
      `/conversation/${encodeURIComponent(conversationId)}/title`,
      {
        method: "PUT",
        auth: true,
        body: { title },
      },
    );
  },

  async deleteConversation(conversationId: string) {
    return request<void>(
      `/conversation/${encodeURIComponent(conversationId)}`,
      {
        method: "DELETE",
        auth: true,
      },
    );
  },

  // 停止生成本次消息
  async stopGenerateMessage(conversationId: string, messageId: string) {
    return request<void>(
      `/conversation/${encodeURIComponent(conversationId)}/message/${encodeURIComponent(messageId)}/cancellation`,
      {
        method: "POST",
        auth: true,
      },
    );
  },
};
