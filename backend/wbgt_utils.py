import numpy as np

def calculate_wet_bulb(T, RH):
    Tw = (T * np.arctan(0.151977 * np.sqrt(RH + 8.313659))
          + np.arctan(T + RH)
          - np.arctan(RH - 1.676331)
          + 0.00391838 * (RH ** 1.5) * np.arctan(0.023101 * RH)
          - 4.686035)
    return Tw

def calculate_globe_temp(T, solar_radiation, wind_speed):
    Tg = T + (0.0092 * solar_radiation) - (0.108 * wind_speed) + 0.6
    return Tg

def calculate_wbgt(Tw, Tg, Td):
    WBGT = 0.7 * Tw + 0.2 * Tg + 0.1 * Td
    return WBGT

def wbgt_risk_category(wbgt):
    if wbgt < 28:
        return "Low"
    elif wbgt < 30:
        return "Moderate"
    elif wbgt < 32:
        return "High"
    else:
        return "Extreme"