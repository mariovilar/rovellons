"""Command line: `rovellons ingest ...`, `diagnose`, `build table|folds`, `evaluate baselines`."""

import argparse
import json
from datetime import date
from pathlib import Path


def _bundle(validate_only: bool) -> None:
    from rovellons import bundle

    try:
        path = bundle.bundle_dir() if validate_only else bundle.write()
    except bundle.BundleInvalid as invalid:
        print("\n".join(invalid.errors))
        raise SystemExit(1) from None
    except bundle.ProvenanceMissing as missing:
        print(missing)
        raise SystemExit(1) from None
    errors = bundle.validate(path)
    if errors:
        print("\n".join(errors))
        raise SystemExit(1)
    files = [f for f in path.rglob("*") if f.is_file()]
    largest = max((f for f in files if f.parent.name == "seasons"), key=lambda f: f.stat().st_size)
    print(path)
    print(f"total {sum(f.stat().st_size for f in files)} bytes")
    print(f"largest season file {largest.name} {largest.stat().st_size} bytes")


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
    d = src.add_parser("era5-dry", help="ERA5-Land daily max VPD and wind (EDH hourly, H11)")
    d.add_argument("--end", type=date.fromisoformat)
    tl = src.add_parser(
        "era5-tail",
        help="ERA5-Land live tail from the CDS (days after Earth Data Hub) into cds_tail.nc",
    )
    tl.add_argument("--start", type=date.fromisoformat, required=True)
    tl.add_argument("--end", type=date.fromisoformat, required=True)
    so = src.add_parser("era5-soil", help="ERA5-Land daily Jun–Aug soil layer 1 (H12)")
    so.add_argument("--end", type=date.fromisoformat)
    src.add_parser("xema", help="Meteocat XEMA daily station data (open-data portal)")
    src.add_parser(
        "xema-fill",
        help="fill holes of the daily XEMA mirror from the sub-daily data (rain_arms.fill_holes)",
    )
    src.add_parser("rocio", help="AEMET ROCIO_IBEB v2 daily precipitation grid (ADR-0017)")
    src.add_parser("dem", help="ICGC MET-15 terrain model resampled to 90 m (ADR-0017)")
    src.add_parser("corine", help="CORINE 2018 forest polygons, classes 312/313 (ADR-0018)")
    src.add_parser("lithology", help="ICGC lithological groups 1:250,000 (ADR-0020)")
    src.add_parser("mvba", help="ICGC–CREAF basal area 2016–2017, 20 m (ADR-0019)")
    src.add_parser("icgc", help="ICGC land-cover map 2024, 1 m (ADR-0025)")
    src.add_parser("openmeteo", help="Open-Meteo IFS 9 km temperature tail (ADR-0024)")
    nd = src.add_parser("ndvi", help="MODIS MOD13Q1 NDVI via NASA AppEEARS (ADR-0018)")
    nd.add_argument("--end", type=date.fromisoformat, help="last date requested (default today)")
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
    b.add_argument(
        "what",
        choices=[
            "table",
            "folds",
            "elevation",
            "ndvi",
            "basal-area",
            "icgc-forest",
            "lithology",
            "dryness",
            "soil-stress",
            "rain-arm",
            "rain-xema",
        ],
    )
    b.add_argument("--today", type=date.fromisoformat, help="pretend today is this date (table)")
    b.add_argument(
        "--gbif-deliciosi",
        metavar="KEY",
        help="table: pin the Deliciosi GBIF download (default: the newest one)",
    )
    b.add_argument(
        "--gbif-fungi",
        metavar="KEY",
        help="table: pin the fungi GBIF download (default: the newest one)",
    )
    b.add_argument("--arm", choices=["B", "Bp", "C"], help="H10 arm (rain-arm, ADR-0017)")
    b.add_argument(
        "--end",
        type=date.fromisoformat,
        help="last day of M2's XEMA rain (rain-xema, ADR-0021; default: 2026-07-31, the end of "
        "the test seasons; required with --extend)",
    )
    b.add_argument(
        "--extend",
        action="store_true",
        help="rain-xema: extend rain_xema.nc to --end with the frozen stations and calibration",
    )
    e = sub.add_parser("evaluate", help="cross-validate on the training seasons (ADR-0015)")
    e.add_argument(
        "what",
        choices=[
            "baselines",
            "m1",
            "m2",
            "final",
            "effects",
            "hypotheses",
            "day-alignment",
            "h10-accuracy",
            "interp-check",
            "armb-calibration",
            "h10b",
            "h5",
            "h8",
            "h6",
            "h7",
            "h9",
            "h11",
            "h12",
        ],
    )
    e.add_argument(
        "--final-evaluation",
        action="store_true",
        help="allow `evaluate final` to load the frozen test seasons; it runs once",
    )
    fz = sub.add_parser("freeze", help="fit and freeze the live model (ADR-0022)")
    fz.add_argument(
        "what",
        choices=["m2", "aoa", "bands", "cells", "forest-layer", "openmeteo-offsets"],
        help="aoa: area of applicability of M2; bands: the website's four band thresholds; "
        "cells: rewrite cells.json with the current forest share (ADR-0025); forest-layer: "
        "the website's conifer forest images (ADR-0026); openmeteo-offsets: per-point "
        "IFS minus ERA5-Land offsets of the temperature tail (ADR-0024)",
    )
    up = sub.add_parser(
        "update",
        help="daily run: fetch weather, predict new weeks, write live files and the bundle",
    )
    up.add_argument(
        "--today",
        type=date.fromisoformat,
        help="pretend today is this date (date logic only; computed_at keeps the real clock)",
    )
    up.add_argument("--full", action="store_true", help="re-predict every season")
    up.add_argument("--no-fetch", action="store_true", help="use the data on disk; no network")
    rb = sub.add_parser(
        "rebuild",
        help="rebuild the whole forecast state from public sources into a new data root",
    )
    rb.add_argument("--root", type=Path, required=True, help="the new, empty data root")
    rb.add_argument(
        "--accept-differences",
        action="store_true",
        help="go on when the refit differs from the frozen reference (log it in the changelog)",
    )
    rb.add_argument(
        "--chunk-days",
        type=int,
        help="days per interpolation chunk of the rain step (default: rebuild.CHUNK_DAYS); "
        "not a memory bound (the cells per call, rebuild.CELL_CHUNK, are) [DATA]",
    )
    rb.add_argument(
        "--live-from",
        type=Path,
        help="a live archive to keep: PATH/live/ and the manifest.json of the bundle it was "
        "published with, checked against its live_sha256 and copied in first",
    )
    rb.add_argument(
        "--static-from",
        type=Path,
        help="the directory holding the ICGC inputs in the data-root layout, used instead of "
        "downloading them",
    )
    bd = sub.add_parser("bundle", help="write and validate the web data bundle")
    bd.add_argument("--validate-only", action="store_true", help="only validate the bundle")
    ct = sub.add_parser("contract", help="the bundle's JSON Schemas (contracts/bundle/)")
    ct.add_argument("what", choices=["export"])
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
        elif args.source == "era5-dry":
            from rovellons.ingest import era5land

            print(era5land.fetch_dryness(args.end))
        elif args.source == "era5-soil":
            from rovellons.ingest import era5land

            print(era5land.fetch_soil(args.end))
        elif args.source == "era5-tail":
            from rovellons.ingest import cds

            print(f"last complete day: {cds.fetch_tail(args.start, args.end)}")
        elif args.source == "xema":
            from rovellons.ingest import xema

            print(xema.fetch())
        elif args.source == "xema-fill":
            import sys

            from rovellons import rain_arms

            try:
                print(json.dumps(rain_arms.fill_holes(), default=str))
            except rain_arms.FillMismatch as e:
                sys.exit(str(e))
        elif args.source == "rocio":
            from rovellons.ingest import rocio

            print(rocio.fetch())
        elif args.source == "dem":
            from rovellons.ingest import dem

            print(dem.fetch())
        elif args.source == "corine":
            import polars as pl

            from rovellons import paths
            from rovellons.ingest import corine, ndvi

            cells = pl.read_parquet(paths.processed() / "h3r7_cell_point.parquet")["cell"]
            w, s, e, n = ndvi.study_polygon(cells.to_numpy()).bounds
            print(corine.fetch((round(w, 3), round(s, 3), round(e, 3), round(n, 3))))
        elif args.source == "lithology":
            from rovellons.ingest import lithology

            print(lithology.fetch())
        elif args.source == "mvba":
            from rovellons.ingest import mvba

            print(mvba.fetch())
        elif args.source == "icgc":
            from rovellons.ingest import icgc

            print(icgc.fetch())
        elif args.source == "openmeteo":
            from datetime import UTC, datetime

            from rovellons.ingest import openmeteo

            print(openmeteo.fetch_tail(datetime.now(UTC).date()))
        elif args.source == "ndvi":
            from rovellons.ingest import ndvi

            tasks = ndvi.submit(args.end or date.today())
            print(f"{len(tasks)} AppEEARS tasks submitted; waiting for them to finish", flush=True)
            for path in ndvi.fetch():
                print(path)
        elif args.source == "aemet":
            from rovellons.ingest import aemet

            print(aemet.fetch(args.end))
    elif args.command == "diagnose":
        from rovellons import diagnostics

        print(diagnostics.run())
    elif args.command == "build" and args.what == "table":
        from rovellons import table

        pinned = {"deliciosi": args.gbif_deliciosi, "fungi": args.gbif_fungi}
        gbif_keys = {q: k for q, k in pinned.items() if k}
        print(json.dumps(table.build(args.today, gbif_keys), indent=2, default=str))
    elif args.command == "build" and args.what == "elevation":
        from rovellons import terrain

        print(json.dumps(terrain.build(), indent=2))
    elif args.command == "build" and args.what == "ndvi":
        from rovellons import ndvi

        df, skipped = ndvi.build()
        print(f"h3r7_ndvi_month: {df.height} rows, {df['cell'].n_unique()} cells with forest")
        for f in skipped:
            print(f"skipped (no NDVI or reliability layer): {f.parent.name}/{f.name}")
    elif args.command == "build" and args.what == "basal-area":
        from rovellons import basal_area

        df = basal_area.build()
        print(f"h3r7_basal_area: {df.height} cells with coniferous or mixed forest")
    elif args.command == "build" and args.what == "icgc-forest":
        from rovellons import landcover

        df = landcover.build()
        print(f"h3r7_icgc_forest: {df.height} cells covered by the ICGC map")
    elif args.command == "build" and args.what == "lithology":
        from rovellons import lithology

        df = lithology.build()
        print(f"h3r7_lithology: {df.height} cells with coniferous or mixed forest")
    elif args.command == "build" and args.what == "dryness":
        from rovellons import dryness

        df = dryness.build()
        print(f"era5_dryness_week: {df.height} point-weeks")
    elif args.command == "build" and args.what == "soil-stress":
        from rovellons import soil

        df = soil.build()
        print(f"era5_soil_stress: {df.height} point-seasons")
    elif args.command == "build" and args.what == "rain-arm":
        from rovellons import rain_arms

        if args.arm is None:
            parser.error("build rain-arm needs --arm")
        print(rain_arms.build(args.arm))
    elif args.command == "build" and args.what == "rain-xema":
        from rovellons import rain_arms

        if args.extend:
            if args.end is None:
                parser.error("build rain-xema --extend needs --end")
            print(json.dumps(rain_arms.extend_xema(args.end), default=str))
        else:
            print(rain_arms.build_xema(args.end or rain_arms.FROZEN_END))
    elif args.command == "build":
        from rovellons import splits

        print(json.dumps(splits.build(), indent=2))
    elif args.command == "evaluate" and args.what == "baselines":
        from rovellons import baselines

        print(json.dumps(baselines.run(), indent=2))
    elif args.command == "evaluate" and args.what == "m1":
        from rovellons import models

        print(json.dumps(models.run(), indent=2))
    elif args.command == "evaluate" and args.what == "m2":
        from rovellons import m2

        print(json.dumps(m2.run(), indent=2))
    elif args.command == "evaluate" and args.what == "final":
        from rovellons import final

        print(json.dumps(final.run(confirm=args.final_evaluation), indent=2, default=str))
    elif args.command == "evaluate" and args.what == "effects":
        from rovellons import effects

        print(json.dumps(effects.run(), indent=2))
    elif args.command == "freeze" and args.what == "cells":
        from rovellons import frozen

        print(json.dumps(frozen.freeze_cells()))
    elif args.command == "freeze" and args.what == "forest-layer":
        from rovellons import forest_layer

        meta = forest_layer.build()
        print(
            json.dumps(
                {k: v for k, v in meta.items() if k != "tiles"} | {"tiles": len(meta["tiles"])}
            )
        )
    elif args.command == "freeze" and args.what == "openmeteo-offsets":
        from rovellons.ingest import openmeteo

        data = openmeteo.fit_offsets()
        print(
            json.dumps(
                {k: v for k, v in data.items() if k != "points"} | {"points": len(data["points"])}
            )
        )
    elif args.command == "freeze" and args.what == "bands":
        from rovellons import frozen

        print(json.dumps({"thresholds_e4": frozen.freeze_bands()}))
    elif args.command == "update":
        from rovellons import update

        try:
            log = update.run(args.today, full=args.full, fetch=not args.no_fetch)
        except update.UpdateBlocked as blocked:
            print(json.dumps(update.summary(blocked.log)))
            raise SystemExit(2) from None
        print(json.dumps(update.summary(log)))
    elif args.command == "rebuild":
        from rovellons import rebuild, update

        try:
            log = rebuild.run(
                args.root,
                accept_differences=args.accept_differences,
                chunk_days=args.chunk_days or rebuild.CHUNK_DAYS,
                live_from=args.live_from,
                static_from=args.static_from,
            )
        except rebuild.RebuildMismatch as mismatch:
            print(json.dumps(rebuild.summary(mismatch.log)))
            raise SystemExit(3) from None
        except rebuild.RebuildFailed as failed:
            print(json.dumps(rebuild.summary(failed.log)))
            raise SystemExit(1) from None
        except update.UpdateBlocked as blocked:
            blocked_summary = {"status": "blocked", "update_run_id": blocked.log.get("run_id")}
            print(json.dumps(blocked_summary | {"reason": str(blocked)}))
            raise SystemExit(2) from None
        print(json.dumps(rebuild.summary(log)))
    elif args.command == "bundle":
        _bundle(args.validate_only)
    elif args.command == "contract":
        from rovellons import contract, paths

        for path in contract.export_schemas(paths.repo_root() / "contracts" / "bundle"):
            print(path)
    elif args.command == "freeze" and args.what == "aoa":
        from rovellons import aoa, frozen

        train = frozen.training_rows()
        try:
            frozen.check_training(train)
        except frozen.TrainingMismatch as refused:
            print(refused)
            raise SystemExit(1) from None
        model = aoa.fit(train)
        aoa.save(model)
        summary = {
            "training_rows": train.height,
            "d_mean": model.d_mean,
            "threshold": model.threshold,
        }
        print(json.dumps(summary, indent=2))
    elif args.command == "freeze":
        from rovellons import frozen

        try:
            manifest = frozen.freeze()
        except frozen.TrainingMismatch as refused:
            print(refused)
            raise SystemExit(1) from None
        cells = frozen.cells()
        print(json.dumps(manifest, indent=2))
        print(f"stations: {len(frozen.xema_stations())}")
        print(f"cells: {cells.height}")
        print(f"forest cells (share >= {frozen.FOREST_MIN_SHARE}): {frozen.forest_cells().height}")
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
    elif args.command == "evaluate" and args.what == "h6":
        from rovellons import h6

        print(json.dumps(h6.run(), indent=2, default=str))
    elif args.command == "evaluate" and args.what == "h7":
        from rovellons import h7

        print(json.dumps(h7.run(), indent=2, default=str))
    elif args.command == "evaluate" and args.what == "h9":
        from rovellons import h9

        print(json.dumps(h9.run(), indent=2, default=str))
    elif args.command == "evaluate" and args.what == "h11":
        from rovellons import h11

        print(json.dumps(h11.run(), indent=2, default=str))
    elif args.command == "evaluate" and args.what == "h12":
        from rovellons import h12

        print(json.dumps(h12.run(), indent=2, default=str))
    elif args.command == "evaluate" and args.what == "day-alignment":
        from rovellons import stations

        print(json.dumps(stations.run_day_alignment(), indent=2))
    elif args.command == "evaluate":
        from rovellons import hypothesis_tests

        print(json.dumps(hypothesis_tests.run(), indent=2))


if __name__ == "__main__":
    main()
