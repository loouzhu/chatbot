import { CopyOutlined } from "@ant-design/icons";
import { Empty } from "antd";
import styles from "./index.module.less";

export function KnowledgeBasePage() {
  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <CopyOutlined aria-hidden="true" />
        <h1>知识库</h1>
      </header>
      <div className={styles.content}>
        <Empty description="知识库中没有内容" />
      </div>
    </div>
  );
}
