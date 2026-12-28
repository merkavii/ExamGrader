# * ==============================================================================
# *                CLI: Promote / Demote Admin or Super Admin
# * ==============================================================================
# ? Usage:
# ?   python scripts/promote_super_admin.py --username alireza --role super_admin
# ?   python scripts/promote_super_admin.py --username helper --role admin
# ?   python scripts/promote_super_admin.py --username helper --role none

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import select  # noqa: E402

from infrastructure.database.models import UserORM  # noqa: E402
from infrastructure.database.session import SessionLocal, init_db  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Assign admin_role to an existing user")
    parser.add_argument("--username", required=True, help="Username (with or without @)")
    parser.add_argument(
        "--role",
        required=True,
        choices=["super_admin", "admin", "none"],
        help="Admin role to assign",
    )
    args = parser.parse_args()

    init_db()
    clean = args.username.strip().lstrip("@").lower()
    target_role = None if args.role == "none" else args.role

    with SessionLocal() as session:
        user = session.scalars(select(UserORM).where(UserORM.username == clean)).first()
        if not user:
            print(f"ERROR: User '@{clean}' not found.", file=sys.stderr)
            return 1
        user.admin_role = target_role
        user.token_version = int(user.token_version or 0) + 1
        session.commit()
        print(f"OK: @{user.username} ({user.full_name}) admin_role -> {target_role or 'none'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
