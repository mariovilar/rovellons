# Black-box reference for arm B of ADR-0017: meteoland's daily precipitation interpolation on
# its own example data (Catalan XEMA stations, April 2022), exported for comparison with the
# Python implementation (pipeline/src/rovellons/interp.py). meteoland is used, not read.
#
# Outputs (never committed), in data/reference/interp/:
#   stations.csv     stationID, lon, lat, elevation, date, Precipitation
#   targets.csv      target, kind ("same": station sites; "high": same sites +600 m), lon, lat,
#                    elevation, date, Precipitation (meteoland's prediction)
#   params.csv       the interpolation parameters actually used (after initial_Rp is updated)
#
# Run from reference/:  Rscript interp/meteoland_check.R [utm|wgs84]   (outputs in .../interp/<mode>/)

suppressPackageStartupMessages({
  library(meteoland)
  library(sf)
  library(dplyr)
  library(tidyr)
})
options(meteoland_verbosity = FALSE)

out_dir <- file.path("..", "data", "reference", "interp")
dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)

data(meteoland_meteo_example)
# The example data are in WGS 84 degrees. meteoland's C++ code computes planar distances in the
# coordinates' units, while initial_Rp is set from sf::st_distance() in metres, so with degrees
# every station falls inside the radius with almost equal weight. Projecting to ETRS89 / UTM 31N
# (metres) makes both agree. CRS is an argument: "utm" (default) or "wgs84" to reproduce the trap.
args <- commandArgs(trailingOnly = TRUE)
crs_mode <- if (length(args)) args[1] else "utm"
meteo <- meteoland_meteo_example
if (crs_mode == "utm") meteo <- st_transform(meteo, 25831)
out_dir <- file.path(out_dir, crs_mode)
dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)
interpolator <- create_meteo_interpolator(meteo, params = defaultInterpolationParams())
params <- get_interpolation_params(interpolator)
write.csv(data.frame(name = names(params), value = unlist(lapply(params, as.character))),
          file.path(out_dir, "params.csv"), row.names = FALSE)

xy <- st_coordinates(st_transform(meteo, 4326))
stations <- data.frame(stationID = meteo$stationID, lon = xy[, 1], lat = xy[, 2],
                       elevation = meteo$elevation, date = as.Date(meteo$dates),
                       Precipitation = meteo$Precipitation)
write.csv(stations, file.path(out_dir, "stations.csv"), row.names = FALSE)

sites <- meteo |> distinct(stationID, .keep_all = TRUE) |>
  select(stationID, elevation, slope, aspect)
high <- sites
high$elevation <- high$elevation + 600
targets <- rbind(mutate(sites, kind = "same"), mutate(high, kind = "high"))
targets$target <- seq_len(nrow(targets))

res <- interpolate_data(targets, interpolator, variables = "Precipitation")
txy <- st_coordinates(st_transform(res, 4326))
out <- res |> st_drop_geometry() |>
  mutate(lon = txy[, 1], lat = txy[, 2]) |>
  select(target, kind, stationID, lon, lat, elevation, interpolated_data) |>
  unnest(interpolated_data) |>
  transmute(target, kind, stationID, lon, lat, elevation, date = as.Date(dates), Precipitation)
write.csv(out, file.path(out_dir, "targets.csv"), row.names = FALSE)
cat("stations", length(unique(stations$stationID)), "days", length(unique(stations$date)),
    "targets", nrow(targets), "rows", nrow(out), "\n")
print(unlist(params[c("initial_Rp", "alpha_PrecipitationEvent", "N_PrecipitationEvent",
                      "alpha_PrecipitationAmount", "N_PrecipitationAmount",
                      "St_Precipitation", "pop_crit", "f_max")]))

# Same interpolation with the elevation correction switched off (f_max = 0): isolates the
# weights and occurrence from the elevation regression.
prm0 <- defaultInterpolationParams()
prm0$f_max <- 0
interpolator0 <- create_meteo_interpolator(meteo, params = prm0)
res0 <- interpolate_data(mutate(sites, target = seq_len(nrow(sites))), interpolator0,
                         variables = "Precipitation")
out0 <- res0 |> st_drop_geometry() |> select(target, interpolated_data) |>
  unnest(interpolated_data) |> transmute(target, date = as.Date(dates), Precipitation)
write.csv(out0, file.path(out_dir, "targets_fmax0.csv"), row.names = FALSE)

# Leave-one-out cross-validation with the default parameters.
cv <- interpolation_cross_validation(interpolator)
write.csv(as.data.frame(st_drop_geometry(cv$errors)), file.path(out_dir, "cv_errors.csv"),
          row.names = FALSE)
