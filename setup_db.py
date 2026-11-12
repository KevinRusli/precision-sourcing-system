"""Create the MySQL database for the Precision Sourcing System.

Usage:
    python setup_db.py           create the database (refuses if it already exists)
    python setup_db.py --reset   delete the database and build it again
"""
from __future__ import annotations

import argparse
import sys

from mysql.connector import Error

from app import db, installer


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--reset",
        action="store_true",
        help="delete the existing database first (all data in it is lost)",
    )
    args = parser.parse_args()

    try:
        installer.install(reset=args.reset)
    except installer.AlreadyInstalled as exc:
        print(exc)
        return 1
    except Error as exc:
        print(f"Setup failed: {db.describe_error(exc)}")
        print("After fixing the problem, run: python setup_db.py --reset")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
