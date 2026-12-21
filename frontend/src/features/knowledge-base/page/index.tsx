import { CopyOutlined, FileOutlined, PlusOutlined } from "@ant-design/icons";
import { Alert, Button, Empty, Spin } from "antd";
import { useRef, type ChangeEvent } from "react";
import { useMessageApi } from "@/app/context";
import { getErrorMessage } from "@shared/utils/request";
import { useGetAllFiles, useUploadFile } from "../hook/useKnowledgeBase";
import type { KnowledgeBaseFile } from "../type";
import styles from "./index.module.less";

const uploadedFileNamePattern =
  /^knowledge-base\/(.+)-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\.(?:pdf|docx?|txt)$/i;

const updatedAtFormat = new Intl.DateTimeFormat("zh-CN", {
  dateStyle: "medium",
  timeStyle: "short",
  hourCycle: "h23",
});

export function KnowledgeBasePage() {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const messageApi = useMessageApi();
  const {
    data: files,
    error,
    isPending,
    isFetching,
    refetch,
  } = useGetAllFiles();
  const { mutate: uploadFile, isPending: isUploading } = useUploadFile();

  const handleFileClick: (file: KnowledgeBaseFile) => void = (
    file: KnowledgeBaseFile,
  ) => {
    if (file.file_url) {
      window.open(file.file_url, "_blank");
      return;
    }
    messageApi.error("文件链接不存在");
  };

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.currentTarget.files?.[0];
    event.currentTarget.value = "";
    if (!file || isUploading) return;

    uploadFile(file, {
      onSuccess: () => messageApi.success("文件上传成功"),
      onError: (uploadError) => messageApi.error(getErrorMessage(uploadError)),
    });
  };

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <CopyOutlined aria-hidden="true" />
        <h1>知识库</h1>
        <Button
          className={styles.uploadButton}
          icon={<PlusOutlined />}
          loading={isUploading}
          onClick={() => fileInputRef.current?.click()}
        >
          上传文件
        </Button>
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.doc,.docx,.txt"
          onChange={handleFileChange}
          hidden
        />
      </header>
      <div className={styles.content}>
        {error && (
          <Alert
            type="error"
            title="文件列表加载失败"
            description={getErrorMessage(error)}
            showIcon
            action={
              <Button
                size="small"
                aria-label="重试加载文件列表"
                loading={isFetching}
                onClick={() => void refetch()}
              >
                重试
              </Button>
            }
          />
        )}
        {isPending && (
          <div className={styles.status} role="status">
            <Spin size="small" /> 正在加载文件
          </div>
        )}
        {!error && files?.length === 0 && (
          <div className={styles.status}>
            <Empty description="知识库中没有内容" />
          </div>
        )}
        {files && files.length > 0 && (
          <ul className={styles.fileList} aria-label="知识库文件" role="list">
            {files.map((file) => (
              <li key={file.id}>
                <button
                  type="button"
                  className={styles.fileRow}
                  onClick={() => handleFileClick(file)}
                >
                  <FileOutlined
                    className={styles.fileIcon}
                    aria-hidden="true"
                  />
                  <span className={styles.fileName}>
                    {file.file_name.replace(uploadedFileNamePattern, "$1")}
                  </span>
                  <time className={styles.updatedAt} dateTime={file.updated_at}>
                    {updatedAtFormat.format(new Date(file.updated_at))}
                  </time>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
