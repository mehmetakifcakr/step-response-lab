"""Analyze a single step response from an offline CSV capture."""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from dataclasses import asdict, dataclass
from pathlib import Path


REQUIRED_COLUMNS = ("time_s", "setpoint", "output")


@dataclass(frozen=True)
class StepResponseMetrics:
    samples: int
    step_time_s: float
    initial_output: float
    final_output: float
    rise_time_s: float | None
    settling_time_s: float | None
    overshoot_percent: float
    settling_band_fraction: float


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def _crossing_time(times: list[float], normalized: list[float], threshold: float) -> float | None:
    """Return the first threshold crossing, linearly interpolated between samples."""
    if normalized[0] >= threshold:
        return times[0]
    for index in range(1, len(times)):
        before, after = normalized[index - 1], normalized[index]
        if after >= threshold:
            if after == before:
                return times[index]
            fraction = (threshold - before) / (after - before)
            return times[index - 1] + fraction * (times[index] - times[index - 1])
    return None


def analyze(path: str | Path, settling_band: float = 0.02, tail_fraction: float = 0.1) -> StepResponseMetrics:
    """Calculate basic response metrics for one constant-to-constant setpoint step.

    The setpoint must be constant before and after one transition. The initial
    output is the mean before the transition; the final output is the mean of
    the last ``tail_fraction`` of post-step samples.
    """
    if not math.isfinite(settling_band) or not 0 < settling_band < 1:
        raise ValueError("settling_band must be finite and between 0 and 1")
    if not math.isfinite(tail_fraction) or not 0 < tail_fraction <= 1:
        raise ValueError("tail_fraction must be finite and in (0, 1]")

    times: list[float] = []
    setpoints: list[float] = []
    outputs: list[float] = []
    line_numbers: list[int] = []

    with open(path, newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream, strict=True)
        headers = reader.fieldnames
        if not headers or any(headers.count(name) != 1 for name in REQUIRED_COLUMNS):
            raise ValueError("CSV must contain exactly one time_s, setpoint, and output column")

        for row in reader:
            line = reader.line_num
            if None in row:
                raise ValueError(f"line {line}: extra values beyond CSV header")
            try:
                values = [float(row[name]) for name in REQUIRED_COLUMNS]
            except (TypeError, ValueError):
                raise ValueError(f"line {line}: time_s, setpoint, and output must be numeric") from None
            if not all(math.isfinite(value) for value in values):
                raise ValueError(f"line {line}: values must be finite")
            times.append(values[0])
            setpoints.append(values[1])
            outputs.append(values[2])
            line_numbers.append(line)

    if len(times) < 3:
        raise ValueError("at least three samples are required")
    for index in range(1, len(times)):
        if times[index] <= times[index - 1]:
            raise ValueError(f"line {line_numbers[index]}: time_s must be strictly increasing")

    initial_setpoint = setpoints[0]
    step_index = next((i for i, value in enumerate(setpoints) if value != initial_setpoint), None)
    if step_index is None:
        raise ValueError("setpoint does not change")
    if step_index == 0 or step_index == len(setpoints):
        raise ValueError("step must have samples both before and after the transition")
    final_setpoint = setpoints[step_index]
    if any(value != initial_setpoint for value in setpoints[:step_index]):
        raise ValueError("setpoint must remain constant before the step")
    if any(value != final_setpoint for value in setpoints[step_index:]):
        raise ValueError("only one setpoint transition is supported")
    if final_setpoint == initial_setpoint:
        raise ValueError("setpoint step must have a non-zero magnitude")

    initial_output = _mean(outputs[:step_index])
    post_times = times[step_index:]
    post_outputs = outputs[step_index:]
    tail_count = max(1, math.ceil(len(post_outputs) * tail_fraction))
    final_output = _mean(post_outputs[-tail_count:])
    response_amplitude = final_output - initial_output
    if response_amplitude == 0:
        raise ValueError("measured output has no net change")

    direction = 1.0 if response_amplitude > 0 else -1.0
    normalized = [direction * (value - initial_output) / abs(response_amplitude) for value in post_outputs]
    ten_percent = _crossing_time(post_times, normalized, 0.1)
    ninety_percent = _crossing_time(post_times, normalized, 0.9)
    rise_time = None if ten_percent is None or ninety_percent is None else max(0.0, ninety_percent - ten_percent)

    allowed_error = abs(response_amplitude) * settling_band
    settled_index = next(
        (i for i in range(len(post_outputs)) if all(abs(value - final_output) <= allowed_error for value in post_outputs[i:])),
        None,
    )
    settling_time = None if settled_index is None else post_times[settled_index] - post_times[0]
    peak_deviation = max(0.0, max(direction * (value - final_output) for value in post_outputs))
    overshoot_percent = 100.0 * peak_deviation / abs(response_amplitude)

    return StepResponseMetrics(
        samples=len(times),
        step_time_s=post_times[0],
        initial_output=initial_output,
        final_output=final_output,
        rise_time_s=rise_time,
        settling_time_s=settling_time,
        overshoot_percent=overshoot_percent,
        settling_band_fraction=settling_band,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path)
    parser.add_argument("--settling-band", type=float, default=0.02, help="fraction of output step, default 0.02")
    parser.add_argument("--tail-fraction", type=float, default=0.1, help="fraction of post-step samples used for final value")
    parser.add_argument("--json", action="store_true", dest="json_output", help="print metrics as JSON")
    args = parser.parse_args(argv)
    try:
        metrics = analyze(args.csv_file, args.settling_band, args.tail_fraction)
    except (OSError, csv.Error, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    result = asdict(metrics)
    if args.json_output:
        print(json.dumps(result, indent=2))
    else:
        print(f"Samples: {metrics.samples}")
        print(f"Step time: {metrics.step_time_s:g} s")
        print(f"Initial output: {metrics.initial_output:g}")
        print(f"Final output: {metrics.final_output:g}")
        if metrics.rise_time_s is None:
            print("10–90% rise time: not reached")
        else:
            print(f"10–90% rise time: {metrics.rise_time_s:g} s")
        if metrics.settling_time_s is None:
            print("Settling time: not settled")
        else:
            print(f"Settling time: {metrics.settling_time_s:g} s")
        print(f"Overshoot: {metrics.overshoot_percent:.2f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
