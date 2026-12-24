import numpy as np
import pandas as pd

from .mineral_service import flag_minerals


def calculate_vshale(
    gr: pd.Series,
    gr_clean: float,
    gr_shale: float,
) -> pd.Series:
    """
    Calculate shale volume using the Linear Gamma Ray method.
    """

    if gr_shale <= gr_clean:
        raise ValueError(
            "Shale GR must exceed clean GR."
        )

    igr = (gr - gr_clean) / (
        gr_shale - gr_clean
    )

    vsh = igr.clip(0, 1)

    return vsh


def calculate_density_porosity(
    rhob: pd.Series,
    rho_matrix: float = 2.65,
    rho_fluid: float = 1.0,
) -> pd.Series:
    """
    Calculate density-derived porosity.

    phi = (rho_matrix - rho_bulk) /
          (rho_matrix - rho_fluid)
    """

    if rho_matrix <= rho_fluid:
        raise ValueError(
            "Matrix density must be greater than fluid density."
        )

    phi = (
        rho_matrix - rhob.where(rhob > 0)
    ) / (
        rho_matrix - rho_fluid
    )

    return phi.clip(0, 1)


def calculate_neutron_density_porosity(
    nphi: pd.Series,
    density_phi: pd.Series,
) -> pd.Series:
    """
    Simple neutron-density average.
    """

    phi = (
        nphi + density_phi
    ) / 2

    return phi.clip(0, 1)


def calculate_archie_sw(
    rt: pd.Series,
    porosity: pd.Series,
    rw: float,
    a: float = 1.0,
    m: float = 2.0,
    n: float = 2.0,
) -> pd.Series:
    """
    Calculate water saturation using Archie.

    Sw = [(a * Rw) /
          (phi^m * Rt)]^(1/n)
    """

    if not np.isfinite([rw, a, m, n]).all() or min(rw, a, m, n) <= 0:
        raise ValueError("Archie parameters must be positive and finite")
    rt = rt.where((rt > 0) & np.isfinite(rt))
    porosity = porosity.where((porosity > 0) & np.isfinite(porosity))
    numerator = a * rw

    denominator = (
        porosity ** m
    ) * rt

    sw = (
        numerator / denominator
    ) ** (1 / n)

    return sw.clip(0, 1)


def pay_mask(df, max_vsh, min_porosity, max_sw):
    valid = np.isfinite(df[["VSH", "POROSITY", "SW"]]).all(axis=1)
    return (valid & (df["VSH"] <= max_vsh)
            & (df["POROSITY"] >= min_porosity) & (df["SW"] <= max_sw))


def identify_pay_zones(
    dataframe: pd.DataFrame,
    vsh_cutoff: float = 0.40,
    porosity_cutoff: float = 0.10,
    sw_cutoff: float = 0.60,
) -> pd.DataFrame:
    """Raw qualifying samples, before the gross thickness filter."""
    return dataframe.assign(PAY=pay_mask(dataframe, vsh_cutoff, porosity_cutoff, sw_cutoff))


def run_petrophysical_analysis(
    dataframe: pd.DataFrame,
    gr_clean: float = 20.0,
    gr_shale: float = 120.0,
    rho_matrix: float = 2.65,
    rho_fluid: float = 1.0,
    rw: float = 0.05,
    a: float = 1.0,
    m: float = 2.0,
    n: float = 2.0,
    vsh_cutoff: float = 0.40,
    porosity_cutoff: float = 0.10,
    sw_cutoff: float = 0.60,
    vsh_model="linear",
    porosity_basis="total",
    sw_model="archie",
    phi_sh=None,
    r_sh=None,
) -> pd.DataFrame:

    if vsh_model not in ("linear", "larionov_older") or sw_model not in ("archie", "indonesia"):
        raise ValueError("Unsupported shale or saturation model")
    if porosity_basis not in ("total", "effective"):
        raise ValueError("Unsupported porosity basis")
    if phi_sh is not None and not 0 <= phi_sh <= 1:
        raise ValueError("Shale porosity must be a fraction from 0 to 1")
    if porosity_basis == "effective" and phi_sh is None:
        raise ValueError("Effective porosity requires a shale porosity estimate")
    if sw_model == "indonesia" and (porosity_basis != "effective" or r_sh is None
                                    or not np.isfinite(r_sh) or r_sh <= 0):
        raise ValueError("Indonesia requires effective porosity and positive shale resistivity")

    df = dataframe.replace([np.inf, -np.inf], np.nan)

    required_curves = [
        "GR",
        "RHOB",
        "RT",
    ]

    missing = [
        curve
        for curve in required_curves
        if curve not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing required curves: {missing}"
        )

    # -----------------------------
    # Vshale
    # -----------------------------

    df["VSH"] = calculate_vshale(
        df["GR"],
        gr_clean,
        gr_shale,
    )
    df["IGR"] = df["VSH"]
    if vsh_model == "larionov_older":
        df["VSH"] = 0.33 * (2 ** (2 * df["IGR"]) - 1)


    # -----------------------------
    # Density Porosity
    # -----------------------------

    df["DENSITY_POROSITY"] = (
        calculate_density_porosity(
            df["RHOB"],
            rho_matrix,
            rho_fluid,
        )
    )


    # -----------------------------
    # Porosity
    # -----------------------------

    if "NPHI" in df.columns:

        df["POROSITY"] = (
            calculate_neutron_density_porosity(
                df["NPHI"],
                df["DENSITY_POROSITY"],
            )
        )

    else:

        df["POROSITY"] = (
            df["DENSITY_POROSITY"]
        )


    # -----------------------------
    # Water Saturation
    # -----------------------------

    # Salt and coal hold no usable porosity, whatever the density log implies.
    df["MINERAL"] = flag_minerals(df)
    df.loc[df.MINERAL.notna(), "POROSITY"] = 0.0
    df["PHIT"] = df["POROSITY"]
    df["PHIE"] = np.nan if phi_sh is None else (df.PHIT - df.VSH * phi_sh).clip(0, 1)
    if porosity_basis == "effective":
        df["POROSITY"] = df.PHIE

    df["SW_ARCHIE"] = calculate_archie_sw(df.RT, df.POROSITY, rw, a, m, n)
    if sw_model == "indonesia":
        phi = df.PHIE.where(df.PHIE > 0)
        rt = df.RT.where(df.RT > 0)
        shale = df.VSH ** (1 - df.VSH / 2) / np.sqrt(r_sh)
        matrix = np.sqrt(phi ** m / (a * rw))
        df["SW"] = ((1 / (np.sqrt(rt) * (shale + matrix))) ** (2 / n)).clip(0, 1)
    else:
        df["SW"] = df.SW_ARCHIE
    return identify_pay_zones(df, vsh_cutoff, porosity_cutoff, sw_cutoff)
