"""
mortality_risk.py

Translates this project's WBGT forecasts into an estimated Mortality Risk
Index for Ahmedabad -- the piece the SIH problem statement asks for
explicitly ("link WBGT directly to an automated Mortality Risk Index"),
which the rest of the pipeline computes hazard categories for but never
quantifies.

--------------------------------------------------------------------------
CALIBRATION -- where every number below comes from
--------------------------------------------------------------------------

1. Baseline daily mortality (BASELINE_DAILY_DEATHS_CITY):
   Wei et al. 2021, "Assessing mortality risk attributable to high ambient
   temperatures in Ahmedabad, 1987 to 2017" (Environmental Research
   198:111232). Table 1 reports a mean of 89.2 all-cause deaths per day
   across Ahmedabad Municipal Corporation during the summer months
   (March-June), averaged over 1987-2017.

2. Heat-mortality relative risk (OBSERVED_RELATIVE_RISK):
   Azhar et al. 2014, "Heat-Related Mortality in India: Excess All-Cause
   Mortality Associated with the 2010 Ahmedabad Heat Wave" (PLOS ONE).
   Reports a mortality rate ratio of 1.76 (95% CI 1.67-1.83) for the
   intense-heat week of May 19-25, 2010, versus the reference week of
   May 12-18, 2010, in the same year.

3. The WBGT values for those exact two weeks (WBGT_REFERENCE_WEEK_MEAN,
   WBGT_HEATWAVE_WEEK_MEAN) are NOT invented -- they were computed by
   averaging this project's own historical_fetch.py output
   (wbgt_may2010_daily_summary.json, built from ERA5 reanalysis data)
   over those two calendar-date ranges. See the docstring constants below
   for the exact values and how to reproduce them.

Fitting a log-linear relative-risk model, RR(WBGT) = exp(BETA * (WBGT -
WBGT_ref)), through those two real, dated anchor points gives BETA ~=
0.40 per degree WBGT. Log-linear RR is the same functional form used by
the DLNM heat-mortality literature for this city (Wei et al., Ingole et
al., Azhar et al.) -- this is a two-point fit to that same functional
form, not a different methodology invented for this project.

--------------------------------------------------------------------------
CAVEATS -- read before presenting these numbers to judges or officials
--------------------------------------------------------------------------
- This is a two-point calibration, not a full multi-year DLNM regression.
  It is a defensible, literature-grounded approximation for an early-
  warning MVP -- not a substitute for fitting a proper model on multiple
  years of local mortality records, which is what a production deployment
  would need.
- The curve is only validated within the WBGT range actually observed in
  May 2010 (~28-33 C). Predictions outside VALIDATED_WBGT_MIN/MAX are
  extrapolations; estimate_city_mortality() and estimate_ward_mortality()
  flag this via the "extrapolated" field so the frontend/report can show
  a confidence caveat instead of presenting a bare number.
- Ward-level mortality scales the CITY baseline down by each ward's
  population share, then scales the EXCESS (heat-attributable) portion of
  risk by the existing socioeconomic vulnerability_multiplier from
  ward_vulnerability.py. That is a modeling assumption (vulnerability
  amplifies the heat penalty, not the non-heat baseline rate) -- it is
  not itself an empirical finding for these specific wards.
- HOSPITALIZATION_TO_DEATH_RATIO is a placeholder. No public India- or
  Ahmedabad-specific heat hospitalization-to-mortality ratio was found
  when this was written. Replace it with real AMC/civil hospital
  admissions data before using hospitalization numbers in any real
  advisory -- until then, treat that one field as illustrative only.
"""

import math

# --- Calibration constants -------------------------------------------------

# Wei et al. 2021, Environ Res 198:111232, Table 1.
BASELINE_DAILY_DEATHS_CITY = 89.2

# Computed from this project's own wbgt_may2010_daily_summary.json,
# averaging "peak_wbgt" over the two calendar-date ranges Azhar et al.
# (2014) used as their reference and heat-wave weeks.
WBGT_REFERENCE_WEEK_MEAN = 30.686   # May 12-18, 2010
WBGT_HEATWAVE_WEEK_MEAN = 32.103    # May 19-25, 2010
OBSERVED_RELATIVE_RISK = 1.76       # Azhar et al. 2014, 95% CI 1.67-1.83

# Fitted log-linear slope: RR = exp(BETA * (WBGT - WBGT_REFERENCE_WEEK_MEAN))
BETA = math.log(OBSERVED_RELATIVE_RISK) / (WBGT_HEATWAVE_WEEK_MEAN - WBGT_REFERENCE_WEEK_MEAN)

# Range the model is actually validated over -- see caveats above.
VALIDATED_WBGT_MIN = 28.0
VALIDATED_WBGT_MAX = 33.0

# PLACEHOLDER. See module docstring caveat #4.
HOSPITALIZATION_TO_DEATH_RATIO = 8.0

# Safety ceiling on RR, purely to stop the exponential from producing
# absurd numbers when someone feeds /api/simulate an extreme what-if
# WBGT (e.g. 45+). NOT a calibrated value -- it's set well above the
# highest RR actually documented for Ahmedabad (2.34 pre-HAP, 2.12 for
# May 2010, per Azhar et al. 2014 / the HAP evaluation study) so it never
# binds within the realistic range, and only kicks in for inputs already
# far outside anything the model was fit on.
MAX_MODELED_RR = 6.0


def estimate_relative_risk(wbgt):
    """
    Estimated all-cause mortality relative risk (RR) at a given WBGT,
    relative to the "normal hot-season" baseline (WBGT_REFERENCE_WEEK_MEAN).

    Floored at 1.0: below the reference WBGT this model claims no added
    heat risk, but it does NOT claim a protective effect either -- we
    have no calibration evidence for that, so we simply don't extrapolate
    a below-baseline benefit.

    Capped at MAX_MODELED_RR: see that constant's comment. This only
    affects WBGT values well beyond anything observed in the calibration
    data, and estimate_city_mortality()/estimate_ward_mortality() will
    still flag those results as "extrapolated".
    """
    if wbgt <= WBGT_REFERENCE_WEEK_MEAN:
        return 1.0
    rr = math.exp(BETA * (wbgt - WBGT_REFERENCE_WEEK_MEAN))
    return min(rr, MAX_MODELED_RR)


def is_extrapolated(wbgt):
    """True if this WBGT falls outside the range the model was calibrated on."""
    return wbgt < VALIDATED_WBGT_MIN or wbgt > VALIDATED_WBGT_MAX


def estimate_city_mortality(wbgt):
    """
    City-wide predicted daily deaths, excess (heat-attributable) deaths,
    and a placeholder hospitalization estimate for a single WBGT value.
    """
    rr = estimate_relative_risk(wbgt)
    predicted_deaths = BASELINE_DAILY_DEATHS_CITY * rr
    excess_deaths = predicted_deaths - BASELINE_DAILY_DEATHS_CITY
    predicted_hospitalizations = excess_deaths * HOSPITALIZATION_TO_DEATH_RATIO

    return {
        "wbgt": round(wbgt, 2),
        "relative_risk": round(rr, 3),
        "baseline_daily_deaths": BASELINE_DAILY_DEATHS_CITY,
        "predicted_daily_deaths": round(predicted_deaths, 1),
        "excess_deaths": round(excess_deaths, 1),
        "predicted_hospitalizations": round(predicted_hospitalizations, 1),
        "extrapolated": is_extrapolated(wbgt),
    }


def estimate_ward_mortality(wbgt, ward_population, city_total_population, vulnerability_multiplier):
    """
    Ward-level predicted mortality.

    1. Scale the city baseline daily death rate down to this ward's share
       of the total (summed-CSV) population.
    2. Compute the city-wide relative risk for this WBGT.
    3. Scale only the EXCESS portion of that risk by the ward's existing
       socioeconomic vulnerability_multiplier (from ward_vulnerability.py),
       so more vulnerable wards see a larger heat penalty on top of the
       same baseline mortality rate rather than a larger baseline itself.
    """
    if city_total_population <= 0:
        raise ValueError("city_total_population must be > 0")

    ward_baseline_deaths = BASELINE_DAILY_DEATHS_CITY * (ward_population / city_total_population)

    rr_city = estimate_relative_risk(wbgt)
    rr_ward = 1.0 + (rr_city - 1.0) * vulnerability_multiplier

    predicted_deaths = ward_baseline_deaths * rr_ward
    excess_deaths = predicted_deaths - ward_baseline_deaths
    predicted_hospitalizations = excess_deaths * HOSPITALIZATION_TO_DEATH_RATIO

    return {
        "ward_baseline_daily_deaths": round(ward_baseline_deaths, 2),
        "relative_risk": round(rr_ward, 3),
        "predicted_daily_deaths": round(predicted_deaths, 2),
        "excess_deaths": round(excess_deaths, 2),
        "predicted_hospitalizations": round(predicted_hospitalizations, 2),
        "extrapolated": is_extrapolated(wbgt),
    }


if __name__ == "__main__":
    # Quick sanity check: does the model reproduce the calibration points
    # it was fit on, and does it behave sensibly outside them?
    print(f"Fitted BETA = {BETA:.4f} per degree WBGT\n")

    for label, wbgt in [
        ("Reference week mean (should give RR ~= 1.00)", WBGT_REFERENCE_WEEK_MEAN),
        ("Heat wave week mean (should give RR ~= 1.76)", WBGT_HEATWAVE_WEEK_MEAN),
        ("Mild day, WBGT 26", 26.0),
        ("Extreme day, WBGT 34", 34.0),
        ("Far outside calibration, WBGT 38", 38.0),
    ]:
        result = estimate_city_mortality(wbgt)
        flag = "  [EXTRAPOLATED]" if result["extrapolated"] else ""
        print(f"{label}: WBGT={wbgt:.2f} -> RR={result['relative_risk']}, "
              f"predicted deaths/day={result['predicted_daily_deaths']}, "
              f"excess={result['excess_deaths']}{flag}")
