"""角色回复口癖：由数据库配置决定是否追加。"""


def with_reply_suffix(
    text: str, suffix: str | None, enabled: bool = True
) -> str:
    """在助手回复末尾追加角色口癖；关闭、为空或已存在时不追加。"""
    suffix = (suffix or "").strip()
    body = text.rstrip()
    if not enabled or not suffix or body.endswith(suffix):
        return body
    return f"{body} {suffix}"
