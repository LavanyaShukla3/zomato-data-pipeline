"""Upload local CSV/CSV.GZ files to ZOMATO_DB.RAW.ZOMATO_STAGE.

Create the database, schema, and internal stage in Snowsight first.
Browser authentication requires configured SSO. Use --auth password for
a hidden password prompt instead. No password is stored in this script.
This uploads files only. Loading tables with COPY INTO is a separate step.
"""

import argparse
from getpass import getpass
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--account", required=True, help="Snowflake ORG-ACCOUNT identifier")
    parser.add_argument("--user", required=True, help="Snowflake login name")
    parser.add_argument(
        "--auth",
        choices=("browser", "password"),
        default="browser",
        help="browser requires SSO; password prompts securely (default: browser)",
    )
    parser.add_argument("files", nargs="+", type=Path, help="Local .csv or .csv.gz files")
    args = parser.parse_args()

    files = [path.expanduser().resolve() for path in args.files]
    for path in files:
        if not path.is_file():
            parser.error(f"File not found: {path}")
        if not path.name.lower().endswith((".csv", ".csv.gz")):
            parser.error(f"Expected a .csv or .csv.gz file: {path}")

    import snowflake.connector

    if args.auth == "password":
        password = getpass("Snowflake password (input hidden): ")
        if not password:
            parser.error("Snowflake password cannot be empty")
        connection = snowflake.connector.connect(
            account=args.account,
            user=args.user,
            authenticator="snowflake",
            password=password,
        )
    else:
        connection = snowflake.connector.connect(
            account=args.account,
            user=args.user,
            authenticator="externalbrowser",
        )

    with connection:
        with connection.cursor() as cursor:
            for path in files:
                print(f"Uploading {path.name} ({path.stat().st_size / 1024**2:.1f} MiB)...", flush=True)
                source = path.as_uri().replace("'", "''")
                cursor.execute(
                    f"PUT '{source}' @ZOMATO_DB.RAW.ZOMATO_STAGE "
                    "AUTO_COMPRESS=TRUE PARALLEL=8 OVERWRITE=FALSE"
                )
                results = cursor.fetchall()
                if not results:
                    raise RuntimeError(f"PUT returned no upload results for {path.name}")
                for result in results:
                    print(f"{result[0]} -> {result[1]}: {result[6]} {result[7]}", flush=True)
                    if result[6] not in ("UPLOADED", "SKIPPED"):
                        raise RuntimeError(f"Upload failed for {path.name}: {result}")

            cursor.execute("LIST @ZOMATO_DB.RAW.ZOMATO_STAGE")
            print("\nFiles currently in the stage:")
            for row in cursor.fetchall():
                print(row[0])


if __name__ == "__main__":
    main()
