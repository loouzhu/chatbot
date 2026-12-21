# RAG 测试运行结果

在仓库根目录使用后端虚拟环境执行 `python test/rag/run_test.py`。脚本会为本次运行创建独立的 `run-<UTC时间>.jsonl`。

每条问题记录包含预期答案与来源、实际召回文档与片段分数、实际回答和执行错误。若加载语料或构建索引失败，文件保存初始化错误。运行需要 `PATH` 中的 LibreOffice `soffice` 来解析旧版 DOC，也需要已配置的文档 Embedding 和 DeepSeek 模型服务。

向量存放在进程内临时 Qdrant 集合 `rag_benchmark`，进程结束后释放。结果中记录每个问题的实际召回和回答，便于与预期人工对照。
