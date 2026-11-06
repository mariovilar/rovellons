"""Command line: `rovellons ingest ...`, `diagnose`, `build table|folds`, `evaluate baselines`."""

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
    t = src.add_parser("era5-temp", help="ERA5-Land daily Tmax/Tmin (Earth Data Hub hourly)")
    t.add_argument("--end", type=date.fromisoformat)
    src.add_parser("xema", help="Meteocat XEMA daily station data (open-data portal)")
    src.add_parser("rocio", help="AEMET ROCIO_IBEB v2 daily precipitation grid (ADR-0017)")
    src.add_parser("dem", help="ICGC MET-15 terrain model resampled to 90 m (ADR-0017)")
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
    b.add_argument("what", choices=["table", "folds", "elevation", "rain-arm"])
    b.add_argument("--today", type=date.fromisoformat, help="pretend today is this date (table)")
    b.add_argument("--arm", choices=["B", "Bp", "C"], help="H10 arm (rain-arm, ADR-0017)")
    e = sub.add_parser("evaluate", help="cross-validate on the training seasons (ADR-0015)")
    e.add_argument(
        "what",
        choices=[
            "baselines",
            "m1",
            "effects",
            "hypotheses",
            "day-alignment",
            "h10-accuracy",
            "interp-check",
            "armb-calibration",
            "h10b",
            "h5",
            "h8",
        ],
    )
    x = sub.add_parser("export", help="write inputs for the R verification bench (reference/)")
    x.add_argument("what", choices=["m1-reference"])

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

            print(era5land.fetch_temperature(args.end))
        elif args.source == "xema":
            from rovellons.ingest import xema

            print(xema.fetch())
        elif args.source == "rocio":
            from rovellons.ingest import rocio

            print(rocio.fetch())
        elif args.source == "dem":
            from rovellons.ingest import dem

            print(dem.fetch())
        elif args.source == "aemet":
            from rovellons.ingest import aemet

            print(aemet.fetch(args.end))
    elif args.command == "diagnose":
        from rovellons import diagnostics

        print(diagnostics.run())
    elif args.command == "build" and args.what == "table":
        from rovellons import table

        print(json.dumps(table.build(args.today), indent=2, default=str))
    elif args.command == "build" and args.what == "elevation":
        from rovellons import terrain

        print(json.dumps(terrain.build(), indent=2))
    elif args.command == "build" and args.what == "rain-arm":
        from rovellons import rain_arms

        if args.arm is None:
            parser.error("build rain-arm needs --arm")
        print(rain_arms.build(args.arm))
    elif args.command == "build":
        from rovellons import splits

        print(json.dumps(splits.build(), indent=2))
    elif args.command == "evaluate" and args.what == "baselines":
        from rovellons import baselines

        print(json.dumps(baselines.run(), indent=2))
    elif args.command == "evaluate" and args.what == "m1":
        from rovellons import models

        print(json.dumps(models.run(), indent=2))
    elif args.command == "evaluate" and args.what == "effects":
        from rovellons import effects

        print(json.dumps(effects.run(), indent=2))
    elif args.command == "export":
        from rovellons import effects

        print(json.dumps(effects.export_reference(), indent=2))
    elif args.command == "evaluate" and args.what == "armb-calibration":
        from rovellons import h10

        print(json.dumps(h10.calibrate_arm_b()["chosen"], indent=2))
    elif args.command == "evaluate" and args.what == "interp-check":
        from rovellons import interp_check

        print(json.dumps(interp_check.run(), indent=2))
    elif args.command == "evaluate" and args.what == "h10-accuracy":
        from rovellons import h10

        print(json.dumps(h10.run_accuracy(), indent=2))
    elif args.command == "evaluate" and args.what == "h10b":
        from rovellons import h10

        print(json.dumps(h10.run_h10b(), indent=2, default=str))
    elif args.command == "evaluate" and args.what == "h5":
        from rovellons import h5

        print(json.dumps(h5.run(), indent=2, default=str))
    elif args.command == "evaluate" and args.what == "h8":
        from rovellons import h8

        print(json.dumps(h8.run(), indent=2, default=str))
    elif args.command == "evaluate" and args.what == "day-alignment":
        from rovellons import stations

        print(json.dumps(stations.run_day_alignment(), indent=2))
    elif args.command == "evaluate":
        from rovellons import hypothesis_tests

        print(json.dumps(hypothesis_tests.run(), indent=2))


if __name__ == "__main__":
    main()
