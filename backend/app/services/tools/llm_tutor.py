"""AI 大模型工具：RAG、Transformer、微调、Prompt、Embedding 等概念讲解。"""

_TOPICS: list[tuple[tuple[str, ...], str]] = [
    (
        ("rag",),
        "RAG（检索增强生成）是先从知识库检索相关片段，再把片段放进上下文让模型回答。"
        "好处是答案有据可查、知识可更新，不必重新训练模型。",
    ),
    (
        ("transformer",),
        "Transformer 是基于自注意力机制的神经网络结构，能并行处理整段文本并建模词与词的关系，"
        "是现在大多数大语言模型的基础架构。",
    ),
    (
        ("微调", "fine-tune"),
        "微调是在预训练模型上用少量领域数据继续训练，让模型更贴合特定任务或说话风格；"
        "成本远低于从头训练。",
    ),
    (
        ("prompt", "提示词"),
        "Prompt 是给模型的指令和示例。写清楚角色、任务、格式与示例，通常能得到更稳定的输出。",
    ),
    (
        ("embedding", "向量", "嵌入"),
        "Embedding 把文本映射成向量，语义相近的文本向量距离更近，常用于语义检索、聚类和推荐。",
    ),
    (
        ("大模型", "大语言模型", "llm", "大模型概念"),
        "大语言模型是在海量文本上预训练、参数量很大的模型，通过预测下一个词学习语言规律，"
        "再经指令微调学会按要求回答。",
    ),
]


def run(message: str) -> dict:
    lowered = message.lower()
    for keywords, answer in _TOPICS:
        if any(keyword in lowered for keyword in keywords):
            return {
                "params": {"message": message},
                "result": {"answer": answer, "kind": "llm"},
                "answer": answer,
            }
    hint = "可以问我 RAG、Transformer、微调、Prompt、Embedding 等大模型概念。"
    return {
        "params": {"message": message},
        "result": {"answer": hint, "kind": "hint"},
        # 未命中确定性知识点时不直接回复，交给聊天模型自然作答
        "answer": "",
    }
