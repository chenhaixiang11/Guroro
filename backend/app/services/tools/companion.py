"""情感陪伴工具：本身不产出固定答案，由聊天 Provider 生成最终回复。"""


def run(message: str) -> dict:
    return {
        "params": {"message": message},
        "result": {"kind": "companion"},
        "answer": "",
    }
