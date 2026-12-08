import { request } from "@shared/utils/request";
import type { KnowledgeBaseFile } from "../type";

export const knowledgeBaseAPi = {
  // 文件上传
  async uploadFile(file: File) {
    const formData = new FormData();
    formData.append("file", file);
    return request<KnowledgeBaseFile>("/rag/upload", {
      method: "POST",
      auth: true,
      body: formData,
    });
  },

  // 获取知识库中所有文件
  async getAllFiles(signal?: AbortSignal): Promise<KnowledgeBaseFile[]> {
    return request<KnowledgeBaseFile[]>("/rag/all-files", {
      method: "GET",
      auth: true,
      signal,
    });
  },
};
