"""Command line: `rovellons ingest ...`, `rovellons diagnose`, `rovellons build table`."""

import argparse
import json
from datetime import date


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="rovellons")
    sub = parser.add_subparsers(dest="command", required=True)

    ingest = sub.add_parser("ingest", help="download a public source to data/raw/")
    src = ingest.add_subparsers(dest="source", required=True)
    src.add_parser("boundary", help="Catalonia boundary (ICGC)")
    g = src.add_parser("gbif", help="GBIF download with a DOI")
    g.add_argument("query", choices=["deliciosi", "fungi"])
    g.add_argument("--key", help="resume an existing download instead of requesting a new one")
    p = src.add_parser("era5-precip", help="ERA5-Land daily precipitation (Earth Data Hub)")
    p.add_argument("--end", type=date.fromisoformat)
    t = src.add_parser("era5-temp", help="ERA5-Land daily Tmax/Tmin (CDS)")
    t.add_argument("--end", type=date.fromisoformat, required=True)
    t.add_argument("--workers", type=int, default=4, help="CDS requests in flight at once")
    src.add_parser("xema", help="Meteocat XEMA daily station data (open-data portal)")
    a = src.add_parser("aemet", help="AEMET OpenData daily climatology, Catalan provinces")
    a.add_argument(
        "--end",
        type=date.fromisoformat,
        required=True,
        help="last day to fetch. A finished window is never requested again, so use a date a few "
        "days before today (AEMET's validation lag: a few days [INF]).",
    )

    sub.add_parser("diagnose", help="date and location diagnostics → data/processed/")
    b = sub.add_parser("build", help="build a derived table")
    b.add_argument("what", choices=["table"])
    b.add_argument("--today", type=date.fromisoformat, help="pretend today is this date")

    args = parser.parse_args(argv)
    if args.command == "ingest":
        if args.source == "boundary":
            from rovellons.ingest import boundary

            print(boundary.download())
        elif args.source == "gbif":
            from rovellons.ingest import gbif

            key = args.key or gbif.request(args.query)
            print(f"GBIF download {key}: waiting for it to finish")
            print(gbif.fetch(args.query, key))
        elif args.source == "era5-precip":
            from rovellons.ingest import era5land

            print(era5land.fetch_precip(args.end))
        elif args.source == "era5-temp":
            from rovellons.ingest import era5land

            print(era5land.fetch_temperature(args.end, args.workers))
        elif args.source == "xema":
            from rovellons.ingest import xema

            print(xema.fetch())
        elif args.source == "aemet":
            from rovellons.ingest import aemet

            print(aemet.fetch(args.end))
    elif args.command == "diagnose":
        from rovellons import diagnostics

        print(diagnostics.run())
    elif args.command == "build":
        from rovellons import table

        print(json.dumps(table.build(args.today), indent=2, default=str))


if __name__ == "__main__":
    main()
