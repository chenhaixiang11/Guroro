"""老库升级到账号版：补 user_id 并把存量数据归到默认用户。

用法（在 backend 目录执行）：
    python scripts/migrate_add_user.py
    python scripts/migrate_add_user.py --database data/companion.db --user-id 1

脚本可重复执行；已迁移过的库不会重复改动。
"""

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings  # noqa: E402
from app.models.database import db_path, init_db  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="给现有数据库补充账号隔离字段")
    parser.add_argument(
        "--database",
        default=None,
        help="数据库路径；默认读取 backend/.env 的 DATABASE_PATH",
    )
    parser.add_argument(
        "--user-id",
        type=int,
        default=1,
        help="存量会话与记忆归属的用户 id，默认 1",
    )
    args = parser.parse_args()

    if args.database:
        settings.database_path = args.database

    init_db(default_user_id=args.user_id)
    print(f"迁移完成：{db_path()}（存量数据归属 user_id={args.user_id}）")


if __name__ == "__main__":
    main()
