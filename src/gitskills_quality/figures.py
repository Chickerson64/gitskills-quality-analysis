"""Render the four aggregate figures for the Phase 1 audit."""

from collections import Counter

from matplotlib import rc_context
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import EngFormatter, PercentFormatter

INK = "#172d3e"
TEAL = "#087c80"
GRAY = "#495e6d"
LIGHT = "#dbe6eb"


def chart(title, subtitle, height=4.2, left=0.13):
    figure = Figure(figsize=(8.2, height), facecolor="white", layout=None)
    FigureCanvasAgg(figure)
    axis = figure.subplots()
    figure.subplots_adjust(left=left, right=0.94, bottom=0.23, top=0.76)
    figure.text(0.07, 0.93, title, fontsize=18, fontweight="bold", color=INK)
    figure.text(0.07, 0.85, subtitle, fontsize=10, color=GRAY)
    axis.spines[["top", "right", "left", "bottom"]].set_visible(False)
    axis.tick_params(length=0, pad=7, colors=GRAY)
    axis.set_axisbelow(True)
    return figure, axis


def save(output, name, figure, footnote):
    figure.text(0.07, 0.05, footnote, fontsize=9, color=GRAY)
    figure.savefig(output / f"{name}.png", dpi=160)
    figure.savefig(output / f"{name}.svg", metadata={"Date": None})


def copy_figure(output, values):
    figure, axis = chart(
        "Most skill contents occur once",
        f"GitSkills sample  •  {len(values):,} distinct Git blob hashes",
    )
    buckets = Counter(value.bit_length() - 1 for value in values)
    positions = range(max(buckets) + 1)
    counts = [buckets[position] for position in positions]
    edges = [2**position for position in range(len(counts) + 1)]
    # Each bucket is a power-of-two range, with a dedicated singleton bucket.
    labels = [
        f"{lo}–{hi - 1}" if hi - lo > 1 else str(lo)
        for lo, hi in zip(edges[:-1], edges[1:], strict=True)
    ]
    axis.bar(positions, counts, color=TEAL, width=0.72)
    axis.set(
        yscale="log",
        ylim=(0.75, max(counts) * 2.4),
        ylabel="Distinct contents (log scale)",
        xlabel="File occurrences per content",
    )
    axis.set_xticks(positions, labels)
    axis.yaxis.set_major_formatter(EngFormatter())
    axis.grid(axis="y", color=LIGHT)
    for x, count in zip(positions, counts, strict=True):
        if count:
            axis.annotate(
                f"{count:,}",
                (x, count),
                xytext=(0, 5),
                textcoords="offset points",
                ha="center",
                fontsize=9,
                color=INK,
            )
    save(
        output,
        "copy_count",
        figure,
        "Occurrences are distinct repository–path pairs. Counts include the representative.",
    )


def size_figure(output, values, summary):
    mid = summary["median"]
    figure, axis = chart(
        "Skill sizes span several orders of magnitude",
        f"GitSkills sample  •  {len(values):,} representative documents  •  Median {mid:,.0f} bytes",
    )
    positive = sorted(value for value in values if value > 0)
    axis.step(
        positive,
        [
            100 * rank / len(values)
            for rank in range(len(values) - len(positive) + 1, len(values) + 1)
        ],
        where="post",
        color=TEAL,
        linewidth=2.3,
    )
    if positive:
        axis.axvline(mid, color=GRAY, linewidth=1, linestyle="--")
    axis.set(
        xscale="log",
        ylim=(0, 104),
        ylabel="Documents at or below size",
        xlabel="Full document UTF-8 bytes (log scale)",
    )
    axis.xaxis.set_major_formatter(EngFormatter())
    axis.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    axis.grid(axis="y", color=LIGHT)
    save(
        output,
        "skill_size",
        figure,
        f"One document per hash, including front matter. Zero-byte documents: {values.count(0):,}.",
    )


def percent_bars(axis, labels, counts, denominators):
    percentages = [
        100 * count / n for count, n in zip(counts, denominators, strict=True)
    ]
    positions = range(len(labels))
    axis.barh(positions, percentages, height=0.55, color=TEAL)
    axis.set_yticks(positions, labels)
    axis.invert_yaxis()
    axis.set_xlim(0, 126)
    axis.set_xticks([0, 25, 50, 75, 100])
    axis.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    axis.grid(axis="x", color=LIGHT)
    for y, percent, count, total in zip(
        positions, percentages, counts, denominators, strict=True
    ):
        axis.text(
            percent + 2, y, f"{count:,} / {total:,}", va="center", fontsize=9, color=INK
        )


def history_figure(output, history):
    figure, axis = chart(
        "Commit-history coverage depends on location",
        "GitSkills sample  •  Coverage within each representative location class",
        left=0.19,
    )
    rows = history["by_unit_location_status"]
    locations = sorted(
        {row["location_class"] for row in rows if row["unit"] == "representative"}
    )
    labels = [*locations, "All representatives", "Other occurrences"]
    counts = [0] * len(labels)
    totals = [0] * len(labels)
    for row in rows:
        indexes = (
            [locations.index(row["location_class"]), len(locations)]
            if row["unit"] == "representative"
            else [len(locations) + 1]
        )
        for index in indexes:
            totals[index] += row["n"]
            if row["status"] == "usable endpoints and count":
                counts[index] += row["n"]
    percent_bars(axis, labels, counts, totals)
    save(
        output,
        "history_coverage",
        figure,
        "Coverage requires ordered, parseable first and last dates and a positive commit count.",
    )


def missing_figure(output, rows, row_counts, representatives):
    figure, axis = chart(
        "Missing metadata varies by field",
        f"GitSkills sample  •  {representatives:,} representatives and {row_counts['repos']:,} repositories",
        height=4.4,
        left=0.28,
    )
    by_field = {(row["unit"], row["field"]): row for row in rows}
    fields = [
        ("representatives", "first_commit_at", "Skill first commit"),
        ("representatives", "description", "Skill description"),
        ("representatives", "content", "Skill text"),
        ("repositories", "license", "Repository license"),
        ("repositories", "language", "Repository language"),
        ("repositories", "stars", "Repository stars"),
    ]
    records = [by_field[(unit, field)] for unit, field, _ in fields]
    percent_bars(
        axis,
        [label for _, _, label in fields],
        [r["null"] + r["blank_text"] for r in records],
        [r["n"] for r in records],
    )
    save(
        output,
        "missing_data",
        figure,
        "Missing means SQL NULL or text empty after trimming ASCII whitespace.",
    )


def render_figures(output, summary, copies, lengths, missing):
    with rc_context(
        {
            "font.family": "DejaVu Sans",
            "svg.hashsalt": "gitskills-phase1",
            "axes.labelcolor": INK,
            "axes.labelpad": 10,
        }
    ):
        copy_figure(output, copies)
        size_figure(
            output,
            lengths["bytes_utf8"],
            summary["representative_lengths"]["bytes_utf8"],
        )
        history_figure(output, summary["history"])
        missing_figure(
            output, missing, summary["row_counts"], len(lengths["bytes_utf8"])
        )
