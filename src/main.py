import argparse
import os

import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
from matplotlib.axes import Axes
import numpy as np
import pandas as pd

marker = ["o", "v", "D", "^", "s", "*"]
color = ["#7F7F7F", "#0000FF", "#00D100", "#CC8800", "#FF33CC", ""]


def parse_input() -> argparse.Namespace:
    try:
        parser = argparse.ArgumentParser(
            description="Automated pipeline to process Excel data into publication-ready figures."
        )

        parser.add_argument(
            "-i", "--input", required=True, type=str, help="Path to input Excel file."
        )

        parser.add_argument(
            "-o",
            "--output-dir",
            type=str,
            default="./figures",
            help="Path to output directory.",
        )

        parser.add_argument(
            "-x",
            "--x-padding",
            type=float,
            default=1.05,
            help="Padding for x-axes. 1 means no padding.",
        )

        parser.add_argument(
            "-y",
            "--y-padding",
            type=float,
            default=1.1,
            help="Padding for y-axes. 1 means no padding.",
        )

        parser.add_argument(
            "-t",
            "--inset-temp",
            type=float,
            default=14.8,
            help="Maximum temperature of the inset.",
        )

        parser.add_argument(
            "-d",
            "--dev-split",
            type=lambda x: str(x).lower() in ["true", "1", "t", "y", "yes"],
            default=True,
            help="Whether to generate separate figures for deviations.",
        )

        parser.add_argument(
            "-g",
            "--tga",
            type=lambda x: str(x).lower() in ["true", "1", "t", "y", "yes"],
            default=False,
            help="Whether to generate TGA figures.",
        )

        parser.add_argument(
            "-m",
            "--make-inset",
            type=lambda x: str(x).lower() in ["true", "1", "t", "y", "yes"],
            default=True,
            help="Whether to make inset deviation figures.",
        )

        parser.add_argument(
            "-k",
            "--transition",
            type=lambda x: str(x).lower() in ["true", "1", "t", "y", "yes"],
            default=False,
            help="Whether to generate transition figures.",
        )

        args = parser.parse_args()

        print(f"Loading data from: {args.input}")
        print(f"Output directory: {args.output_dir}")

        if not os.path.exists(args.output_dir):
            os.makedirs(args.output_dir)

        return args
    except Exception as e:
        print(e)
        exit(1)


def read_excel_file(path: str) -> dict[int | str, pd.DataFrame]:
    with pd.ExcelFile(path, engine="openpyxl") as xls:
        sheet_names = xls.sheet_names
        print(f"Detected sheets: {sheet_names}")

        all_data: dict[int | str, pd.DataFrame] = {}

        for sheet in sheet_names:
            df = pd.read_excel(xls, sheet_name=sheet)
            all_data[sheet] = df

        return all_data


def generate_heat_capacity_figure(
    all_data: dict[int | str, pd.DataFrame], args: argparse.Namespace
) -> None:
    output_dir: str = args.output_dir
    x_pad: float = args.x_padding
    y_pad: float = args.y_padding
    inset_x_max: float = args.inset_temp

    # Import style information
    plt.style.use("./style.mplstyle")

    # Generate Plot (fig, ax) and Inset (ax_inset)
    fig, ax = plt.subplots(figsize=(5, 3.5))

    inset_bounds = (0.50, 0.10, 0.40, 0.40)
    ax_inset = ax.inset_axes(inset_bounds)

    inset_x_min, inset_y_min = 0.0, 0.0

    # Plot Data & Determine Maximum
    max_temperature: float = 0.0
    max_heat_capacity: float = 0.0
    inset_max_heat_capacity: float = 0.0
    i = 0
    for label, df in all_data.items():
        # Plot the Heat Capacity
        add_heat_capacity_plot(
            ax,
            ax_inset,
            str(label),
            df["Measured Temperature"],
            df["Measured Heat Capacity"],
            df["Smoothed Temperature"],
            df["Smoothed Heat Capacity"],
            m=marker[i],
            c=color[i],
        )
        # Determine Maxima
        if df["Measured Temperature"].max() > max_temperature:
            max_temperature = float(df["Measured Temperature"].max())
        if df["Measured Heat Capacity"].max() > max_heat_capacity:
            max_heat_capacity = float(df["Measured Heat Capacity"].max())

        max_idx = index_of_max(df["Measured Temperature"], inset_x_max)
        subset_max = (
            float(df["Measured Heat Capacity"].iloc[:max_idx].max())
            if max_idx != -1
            else 0.0
        )
        if subset_max > inset_max_heat_capacity:
            inset_max_heat_capacity = subset_max
        i += 1

    # Format the Figure
    inset_y_max = inset_max_heat_capacity * y_pad
    format_figure(
        ax,
        ax_inset,
        0.0,
        max_temperature * x_pad,
        0.0,
        max_heat_capacity,
        inset_x_min,
        inset_x_max,
        inset_y_min,
        inset_y_max,
        r"$T\mathrm{/K}$",
        r"$C_{p,\mathrm{m}}\mathrm{\,(J\cdot K^{-1}\!\!\cdot mol^{-1})}$",
    )

    # Save the Figure and Close
    plt.savefig(f"{output_dir}/heat_capacity.svg")
    print(f"Figure saved to: {args.output_dir}/heat_capacity.svg")

    plt.close(fig)


def add_heat_capacity_plot(
    ax: Axes,
    ax_inset: Axes,
    label: str,
    measured_temperature: pd.Series,
    measured_heat_capacity: pd.Series,
    smoothed_temperature: pd.Series,
    smoothed_heat_capacity: pd.Series,
    m: str = "s",
    c: str = "blue",
) -> None:
    # Escape spaces so the LaTeX MathText engine recognizes them
    formatted_label = label.replace(" ", r"\ ")

    ax.plot(
        measured_temperature,
        measured_heat_capacity,
        zorder=5,
        clip_on=False,
        label=rf"$\mathrm{{{formatted_label}}}$",
        marker=m,
        color=c,
    )
    ax.plot(
        smoothed_temperature,
        smoothed_heat_capacity,
        linestyle="-",
        linewidth=0.7,
        color="black",
        marker="None",
        zorder=2,
    )

    if (
        ax_inset is False  # pyright: ignore[reportUnnecessaryComparison]
        or ax_inset is True  # pyright: ignore[reportUnnecessaryComparison]
    ):
        return  # pyright: ignore[reportUnreachable]

    ax_inset.plot(
        measured_temperature,
        measured_heat_capacity,
        zorder=5,
        clip_on=True,
        marker=m,
        color=c,
    )
    ax_inset.plot(
        smoothed_temperature,
        smoothed_heat_capacity,
        linestyle="-",
        linewidth=0.7,
        color="black",
        marker="None",
        zorder=2,
    )


def generate_deviations_figures(
    all_data: dict[int | str, pd.DataFrame], args: argparse.Namespace
) -> None:
    output_dir: str = args.output_dir
    x_pad: float = args.x_padding
    y_pad: float = args.y_padding
    inset_x_max: float = args.inset_temp
    dev_split: bool = args.dev_split

    # Import Style Information
    plt.style.use("./style.mplstyle")

    if dev_split:
        i = 0
        for label, df in all_data.items():
            # Ensure X and Y are aligned by dropping rows with NaNs in either column
            clean_df = (
                df[["Measured Temperature", "Fit Deviations"]]
                .dropna()
                .reset_index(drop=True)
            )

            # Skip plotting if there's no valid deviation data for this set
            if clean_df.empty:
                continue

            fig, ax = plt.subplots(figsize=(5, 3.5))

            inset_bounds = (0.50, 0.10, 0.40, 0.40)
            ax_inset: Axes | bool = False
            if args.make_inset:
                if clean_df["Measured Temperature"].min() < inset_x_max:
                    ax_inset = ax.inset_axes(inset_bounds)

            inset_x_min = 0.0
            inset_min_deviation = 0.0

            # Use clean_df instead of df for all calculations and plotting
            max_temperature = float(clean_df["Measured Temperature"].max()) * x_pad
            min_deviation = float(clean_df["Fit Deviations"].min()) * y_pad
            max_deviation = float(clean_df["Fit Deviations"].max()) * y_pad

            max_idx = index_of_max(clean_df["Measured Temperature"], inset_x_max)
            inset_max_deviation = (
                (float(clean_df["Fit Deviations"].iloc[:max_idx].max()) * y_pad)
                if max_idx != -1
                else 0.0
            )
            inset_min_deviation = (
                (float(clean_df["Fit Deviations"].iloc[:max_idx].min()) * y_pad)
                if max_idx != -1
                else 0.0
            )

            min_idx = index_of_min(
                clean_df["Measured Temperature"], max_temperature * 0.5
            )
            sub_min = (
                float(clean_df["Fit Deviations"].iloc[min_idx:].min())
                if min_idx != -1
                else 0.0
            )
            y_lower_bound = -((max_deviation - sub_min) / 0.4 - max_deviation)
            if args.make_inset:
                if clean_df["Measured Temperature"].min() < inset_x_max:
                    if min_deviation > y_lower_bound:
                        min_deviation = y_lower_bound

            add_deviations_plot(
                ax,
                ax_inset,
                str(label),
                clean_df["Measured Temperature"],
                clean_df["Fit Deviations"],
                m=marker[i],
                c=color[i],
            )

            format_figure(
                ax,
                ax_inset,
                0.0,
                max_temperature,
                min_deviation,
                max_deviation,
                inset_x_min,
                inset_x_max,
                inset_min_deviation,
                inset_max_deviation,
                r"$T\mathrm{/K}$",
                r"$(C - C_{fit}) / C_{fit} \times 100$",
            )

            add_center_line(
                ax, ax_inset, 0.0, max_temperature * x_pad, 0.0, inset_x_max
            )

            ax.legend(
                loc="upper right",
                bbox_to_anchor=(0.95, 0.95),
                frameon=False,
                fontsize=8,
            )

            plt.savefig(f"{output_dir}/deviations_{i}.svg")
            print(f"Figure saved to: {output_dir}/deviations_{i}.svg")
            plt.close(fig)
            i += 1

    else:
        fig, ax = plt.subplots(figsize=(5, 3.5))
        inset_bounds = (0.50, 0.10, 0.40, 0.40)

        ax_inset = False

        if args.make_inset:
            ax_inset = ax.inset_axes(inset_bounds)
        inset_x_min = 0.0
        inset_min_deviation = 0.0

        max_temperature = 0.0
        min_deviation = 0.0
        max_deviation = 0.0
        inset_max_deviation = 0.0
        y_min = 0.0
        i = 0

        for label, df in all_data.items():
            # Ensure X and Y are aligned
            clean_df = (
                df[["Measured Temperature", "Fit Deviations"]]
                .dropna()
                .reset_index(drop=True)
            )

            if clean_df.empty:
                continue

            # Plot the Heat Capacity using clean_df
            add_deviations_plot(
                ax,
                ax_inset,
                str(label),
                clean_df["Measured Temperature"],
                clean_df["Fit Deviations"],
                m=marker[i],
                c=color[i],
            )

            # Determine Maxima
            if clean_df["Measured Temperature"].max() > max_temperature:
                max_temperature = float(clean_df["Measured Temperature"].max())
            if clean_df["Fit Deviations"].max() > max_deviation:
                max_deviation = float(clean_df["Fit Deviations"].max())

            max_idx = index_of_max(clean_df["Measured Temperature"], inset_x_max)
            subset_max_dev = (
                float(clean_df["Fit Deviations"].iloc[:max_idx].max())
                if max_idx != -1
                else 0.0
            )
            if subset_max_dev > inset_max_deviation:
                inset_max_deviation = subset_max_dev

            # Determine Minima
            if clean_df["Fit Deviations"].min() < min_deviation:
                min_deviation = float(clean_df["Fit Deviations"].min())

            subset_min_dev = (
                (float(clean_df["Fit Deviations"].iloc[:max_idx].min()) * y_pad)
                if max_idx != -1
                else 0.0
            )
            if subset_min_dev < inset_min_deviation:
                inset_min_deviation = subset_min_dev

            min_idx = index_of_min(
                clean_df["Measured Temperature"], max_temperature * 0.5
            )
            sub_min_val = (
                float(clean_df["Fit Deviations"].iloc[min_idx:].min())
                if min_idx != -1
                else 0.0
            )
            calculated_ymin = -(
                (max_deviation * y_pad - sub_min_val) / 0.4 - max_deviation * y_pad
            )
            if args.make_inset and calculated_ymin < y_min:
                y_min = calculated_ymin

            i += 1

        if y_min > min_deviation:
            y_min = min_deviation * y_pad

        inset_y_max = inset_max_deviation * y_pad
        format_figure(
            ax,
            ax_inset,
            0.0,
            max_temperature * x_pad,
            y_min,
            max_deviation * y_pad,
            inset_x_min,
            inset_x_max,
            inset_min_deviation,
            inset_y_max,
            r"$T\mathrm{/K}$",
            r"$(C - C_{fit}) / C_{fit} \times 100$",
        )

        add_center_line(ax, ax_inset, 0.0, max_temperature * x_pad, 0.0, inset_x_max)

        ax.legend(
            loc="upper right", bbox_to_anchor=(0.95, 0.95), frameon=False, fontsize=8
        )

        plt.savefig(f"{output_dir}/deviations.svg")
        print(f"Figure saved to: {output_dir}/deviations.svg")
        plt.close(fig)


def add_deviations_plot(
    ax: Axes,
    ax_inset: Axes | bool,
    label: str,
    measured_temperature: pd.Series,
    fit_deviations: pd.Series,
    m: str = "s",
    c: str = "blue",
) -> None:
    # Escape spaces so the LaTeX MathText engine recognizes them
    formatted_label = label.replace(" ", r"\ ")

    ax.plot(
        measured_temperature,
        fit_deviations,
        zorder=5,
        clip_on=False,
        label=rf"$\mathrm{{{formatted_label}}}$",
        marker=m,
        color=c,
    )

    if ax_inset is True or ax_inset is False:
        return

    ax_inset.plot(
        measured_temperature, fit_deviations, zorder=5, clip_on=True, marker=m, color=c
    )


def generate_transition_figures(
    all_data: dict[int | str, pd.DataFrame], args: argparse.Namespace
) -> None:
    output_dir: str = args.output_dir
    top_pad: float = 1.1

    plt.style.use("./style.mplstyle")

    i = 0
    for label, df in all_data.items():
        if df.get("Transition Temperature") is None:
            i += 1
            continue
        if df.get("Transition Heat Capacity") is None:
            i += 1
            continue
        if df.get("Spline Temperature") is None:
            i += 1
            continue
        if df.get("Spline Heat Capacity") is None:
            i += 1
            continue

        fig, ax = plt.subplots(figsize=(5, 3.5))
        formatted_label = str(label).replace(" ", r"\ ")

        temperature = df["Transition Temperature"]
        heat_capacity = df["Transition Heat Capacity"]

        fit_temperature = df["Spline Temperature"]
        fit_heat_capacity = df["Spline Heat Capacity"]

        min_temperature = fit_temperature.min()
        max_temperature = fit_temperature.max()
        min_heat_capacity = fit_heat_capacity.min()
        max_heat_capacity = fit_heat_capacity.max() * top_pad

        ax.plot(
            temperature,
            heat_capacity,
            zorder=5,
            clip_on=False,
            label=rf"$\mathrm{{{formatted_label}}}$",
            marker=marker[i],
            color=color[i],
        )

        ax.plot(
            fit_temperature,
            fit_heat_capacity,
            linestyle="-",
            linewidth=0.7,
            color="black",
            marker="None",
            zorder=2,
        )

        ax.set_xlim(min_temperature, max_temperature)
        ax.set_ylim(min_heat_capacity, max_heat_capacity)

        ax.xaxis.set_major_locator(ticker.MaxNLocator(7))
        ax.yaxis.set_major_locator(ticker.MaxNLocator(7))

        x_ticks = ax.get_xticks()
        y_ticks = ax.get_yticks()
        ax.set_xlim(x_ticks[0], x_ticks[-1])
        ax.set_ylim(y_ticks[0], y_ticks[-1])

        min_temperature, max_temperature = ax.get_xlim()
        min_heat_capacity, max_heat_capacity = ax.get_ylim()

        remove_overlapping_ticks(
            ax, min_temperature, max_temperature, min_heat_capacity, max_heat_capacity
        )

        ax.legend(
            loc="upper right", bbox_to_anchor=(0.95, 0.95), frameon=False, fontsize=8
        )

        ax.set_xlabel(r"$T\mathrm{/K}$")
        ax.set_ylabel(
            r"$C_{p,\mathrm{m}}\mathrm{\,(J\cdot K^{-1}\!\!\cdot mol^{-1})}-C_{p,\mathrm{lattice}}\mathrm{\,(J\cdot K^{-1}\!\!\cdot mol^{-1})}$",
        )

        plt.savefig(f"{output_dir}/transition_{i}.svg")
        print(f"Figure saved to: {output_dir}/transition_{i}.svg")

        plt.close(fig)

        i += 1


def generate_tga_figures(
    all_data: dict[int | str, pd.DataFrame], args: argparse.Namespace
) -> None:
    output_dir: str = args.output_dir
    bottom_pad: float = 0.9

    plt.style.use("./style.mplstyle")

    i = 0
    for label, df in all_data.items():
        fig, ax = plt.subplots(figsize=(5, 3.5))
        formatted_label = str(label).replace(" ", r"\ ")

        temperature = df["TGA Temperature"]
        mass_percent = df["TGA Mass Loss"]

        min_temperature = float(temperature.min())
        max_temperature = float(temperature.max())
        min_mass_percent = float(mass_percent.min())
        max_mass_percent = float(mass_percent.max())

        ax.plot(
            temperature,
            mass_percent,
            linestyle="-",
            linewidth=0.7,
            color=color[i],
            label=rf"$\mathrm{{{formatted_label}}}$",
            marker="None",
            zorder=2,
        )

        ax.set_xlim(min_temperature, max_temperature)
        ax.set_ylim(bottom=min_mass_percent * bottom_pad, top=max_mass_percent)

        ax.xaxis.set_major_locator(ticker.MaxNLocator(7))
        ax.yaxis.set_major_locator(ticker.MaxNLocator(7))

        x_ticks = ax.get_xticks()
        y_ticks = ax.get_yticks()
        ax.set_xlim(x_ticks[0], x_ticks[-1])
        ax.set_ylim(y_ticks[0], y_ticks[-1])

        min_temperature, max_temperature = ax.get_xlim()
        min_mass_limit, max_mass_limit = ax.get_ylim()

        remove_overlapping_ticks(
            ax, min_temperature, max_temperature, min_mass_limit, max_mass_limit
        )

        ax.legend(
            loc="upper right", bbox_to_anchor=(0.95, 0.95), frameon=False, fontsize=8
        )

        ax.set_xlabel(r"$T\mathrm{\circ C}$")
        ax.set_ylabel(r"$\mathrm{Mass/%}$")

        plt.savefig(f"{output_dir}/tga_{i}.svg")
        print(f"Figure saved to: {output_dir}/tga_{i}.svg")

        plt.close(fig)

        i += 1


def add_center_line(
    ax: Axes,
    ax_inset: Axes | bool,
    x_min: float,
    x_max: float,
    inset_x_min: float,
    inset_x_max: float,
) -> None:
    ax.axhline(0, linestyle="-", linewidth=0.7, color="black", zorder=2)

    if ax_inset is not False and ax_inset is not True:
        ax_inset.axhline(0, linestyle="-", linewidth=0.7, color="black", zorder=2)


def format_figure(
    ax: Axes,
    ax_inset: Axes | bool,
    x_min: float,
    x_max: float,
    y_min: float,
    y_max: float,
    inset_x_min: float,
    inset_x_max: float,
    inset_y_min: float,
    inset_y_max: float,
    x_label: str,
    y_label: str,
) -> None:
    # Set Plot Limits
    ax.set_xlim(x_min, x_max)
    ax.set_ylim(bottom=y_min, top=y_max)

    # Set Number of Major Ticks
    ax.xaxis.set_major_locator(ticker.MaxNLocator(7))
    ax.yaxis.set_major_locator(ticker.MaxNLocator(7))

    y_ticks = ax.get_yticks()
    ax.set_ylim(y_ticks[0], y_ticks[-1])

    x_min, x_max = ax.get_xlim()
    y_min, y_max = ax.get_ylim()

    # Remove Ticks Overlapping with Spines
    remove_overlapping_ticks(ax, x_min, x_max, y_min, y_max)

    # Generate Legend & Axis Labels
    ax.legend(loc="upper left", bbox_to_anchor=(0.05, 0.95), frameon=False, fontsize=8)

    ax.set_xlabel(rf"{x_label}")
    ax.set_ylabel(rf"{y_label}")

    # Execute inset formatting ONLY if ax_inset exists
    if ax_inset is not False and ax_inset is not True:
        # Set Inset Limits
        ax_inset.set_xlim(inset_x_min, inset_x_max)
        ax_inset.set_ylim(bottom=inset_y_min, top=inset_y_max)

        # Refactor Inset Spines & Ticks
        ax_inset.yaxis.tick_right()
        ax_inset.yaxis.set_label_position("right")

        ax_inset.spines["top"].set_visible(False)
        ax_inset.spines["left"].set_visible(False)

        ax_inset.tick_params(
            axis="both",
            which="both",
            direction="in",
            top=False,
            left=False,
            right=True,
            bottom=True,
            labelsize=8,
        )

        # Set Number of Inset Major Ticks
        ax_inset.xaxis.set_major_locator(ticker.MaxNLocator(int(inset_x_max / 2 + 1)))
        ax_inset.yaxis.set_major_locator(ticker.MaxNLocator(5))

        ix_ticks = ax_inset.get_xticks()
        iy_ticks = ax_inset.get_yticks()
        ax_inset.set_xlim(ix_ticks[0], ix_ticks[-1])
        ax_inset.set_ylim(iy_ticks[0], iy_ticks[-1])

        inset_x_min, inset_x_max = ax_inset.get_xlim()
        inset_y_min, inset_y_max = ax_inset.get_ylim()

        # Remove Inset Ticks Overlapping with Spines
        remove_overlapping_ticks(
            ax_inset,
            inset_x_min,
            inset_x_max,
            inset_y_min,
            inset_y_max,
            keep_x_zero=True,
            keep_y_max=True,
        )


def remove_overlapping_ticks(
    ax: Axes,
    x_min: float,
    x_max: float,
    y_min: float,
    y_max: float,
    keep_x_zero: bool = False,
    keep_y_max: bool = False,
) -> None:
    x_locs = ax.get_xticks()
    x_ticks = ax.xaxis.get_major_ticks()

    if len(x_locs) == len(x_ticks):
        for loc, tick in zip(x_locs, x_ticks):
            if np.isclose(loc, x_min):
                if not keep_x_zero:
                    tick.tick1line.set_visible(False)
                    tick.tick2line.set_visible(False)
            elif np.isclose(loc, x_max):
                tick.tick1line.set_visible(False)
                tick.tick2line.set_visible(False)

    y_locs = ax.get_yticks()
    y_ticks = ax.yaxis.get_major_ticks()

    if len(y_locs) == len(y_ticks):
        for loc, tick in zip(y_locs, y_ticks):
            if np.isclose(loc, y_max):
                if not keep_y_max:
                    tick.tick1line.set_visible(False)
                    tick.tick2line.set_visible(False)
            elif np.isclose(loc, y_min):
                tick.tick1line.set_visible(False)
                tick.tick2line.set_visible(False)


def index_of_max(arr: pd.Series, target: float) -> int:
    max_val = float("-inf")
    max_idx = -1

    for idx, val in enumerate(arr):
        if target > val > max_val:
            max_val = float(val)
            max_idx = idx

    return max_idx


def index_of_min(arr: pd.Series, target: float) -> int:
    min_val = float("inf")
    min_idx = -1

    for idx, val in enumerate(arr):
        if target < val < min_val:
            min_val = float(val)
            min_idx = idx

    return min_idx


def main() -> None:
    args = parse_input()

    try:
        all_data = read_excel_file(args.input)

        generate_heat_capacity_figure(all_data, args)

        generate_deviations_figures(all_data, args)

        if args.tga is True:
            generate_tga_figures(all_data, args)

        if args.transition is True:
            generate_transition_figures(all_data, args)

    except Exception as e:
        print(e)
        exit(1)

    exit(0)


if __name__ == "__main__":
    main()
