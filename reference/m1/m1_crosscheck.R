# M1 cross-check (ADR-0010, ADR-0016): refit the M1 binomial GAM with mgcv and compare with pygam.
#
# Inputs (from `rovellons export m1-reference`, never committed):
#   data/reference/m1_rows.csv       training cell-weeks: M1 inputs, counts, pygam fitted share
#   data/reference/m1_contrasts.csv  lo/hi input rows of each contrast, with pygam's estimate
# Output:
#   data/reference/m1_mgcv_compare.csv  contrast estimates and 95% intervals, pygam vs mgcv
#
# Same terms and bases as pygam: P-splines (k = 20) for the single smooths, a cyclic P-spline x
# P-spline tensor (k = 10 x 6), and the parametric rain terms of the ADR-0016 amendment 2
# (28-day rain as P + sqrt P; October rain as P + sqrt P in weeks starting November-December).
# Smoothing is chosen by mgcv's REML instead of pygam's CV-tuned penalties: an independent check
# of the smoothing, which is pygam's weak point (ADR-0010).
#
# Run from reference/:  Rscript m1/m1_crosscheck.R

suppressPackageStartupMessages(library(mgcv))

data_dir <- file.path("..", "data", "reference")
rows <- read.csv(file.path(data_dir, "m1_rows.csv"))
con <- read.csv(file.path(data_dir, "m1_contrasts.csv"))
rows$n_miss <- rows$n_bg_obsdays - rows$n_pres_obsdays

form <- cbind(n_pres_obsdays, n_miss) ~
  p_28d + sqrt_p_28d + oct_p + oct_sqrt_p +
  s(wet_28d, bs = "ps", k = 20) + s(p_season, bs = "ps", k = 20) +
  s(tmax_14d, bs = "ps", k = 20) + s(tmin_14d, bs = "ps", k = 20) +
  te(week_phase, clim_tmax, bs = c("cp", "ps"), k = c(10, 6))
fit <- gam(form, family = binomial, data = rows, method = "REML",
           knots = list(week_phase = c(0, 1)))

# Fitted values
p_mgcv <- fitted(fit)
logit <- function(p) log(p / (1 - p))
cat(sprintf("rows %d | fitted share: cor(logit) %.4f, mean |diff| %.5f, max |diff| %.5f\n",
            nrow(rows), cor(logit(p_mgcv), logit(rows$pygam_p)),
            mean(abs(p_mgcv - rows$pygam_p)), max(abs(p_mgcv - rows$pygam_p))))
cat(sprintf("deviance per observer-day: mgcv %.4f\n", deviance(fit) / sum(rows$n_bg_obsdays)))
cat("\nEffective degrees of freedom (mgcv REML):\n")
print(round(summary(fit)$edf, 2))

# Contrasts: lo and hi rows differ only in the contrasted inputs, so the difference of their
# linear-predictor rows isolates the contrasted terms.
z <- qnorm(0.975)
out <- do.call(rbind, lapply(split(con, con$contrast), function(d) {
  lo <- d[d$side == "lo", ]
  hi <- d[d$side == "hi", ]
  xp <- predict(fit, newdata = rbind(lo, hi), type = "lpmatrix")
  delta <- xp[2, ] - xp[1, ]
  est <- sum(delta * coef(fit))
  se <- sqrt(drop(t(delta) %*% vcov(fit) %*% delta))
  # Also with the smoothing-parameter uncertainty correction of vcov.gam(unconditional = TRUE).
  se_u <- sqrt(drop(t(delta) %*% vcov(fit, unconditional = TRUE) %*% delta))
  data.frame(contrast = lo$contrast,
             pygam_estimate = lo$pygam_estimate, pygam_lo = lo$pygam_lo, pygam_hi = lo$pygam_hi,
             mgcv_estimate = est, mgcv_lo = est - z * se, mgcv_hi = est + z * se,
             mgcv_lo_uncond = est - z * se_u, mgcv_hi_uncond = est + z * se_u)
}))
direction <- function(lo, hi) ifelse(lo > 0, "+", ifelse(hi < 0, "-", "0"))
out$pygam_direction <- direction(out$pygam_lo, out$pygam_hi)
out$mgcv_direction <- direction(out$mgcv_lo, out$mgcv_hi)
out$agree <- out$pygam_direction == out$mgcv_direction
rownames(out) <- NULL
cat("\nContrasts (logit, 5th -> 95th percentile, 95% interval):\n")
print(out, digits = 3)
write.csv(out, file.path(data_dir, "m1_mgcv_compare.csv"), row.names = FALSE)
