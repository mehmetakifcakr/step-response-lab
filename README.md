# Step Response Lab

[![Tests](https://github.com/mehmetakifcakr/step-response-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/mehmetakifcakr/step-response-lab/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A small, dependency-free Python CLI for calculating basic step-response metrics from an offline control-system or actuator capture. It reads CSV data and never connects to or controls hardware.

## Quick start

Requires Python 3.10 or newer. No third-party packages are needed.

```sh
python3 step_response_lab.py examples/sample.csv
python3 step_response_lab.py examples/sample.csv --json
python3 -m unittest discover -s tests -v
```

Expected input columns are `time_s`, `setpoint`, and `output`. The file must contain one stable setpoint before a single transition and one stable setpoint after it. Timestamps must be finite and strictly increasing. A second setpoint change is rejected instead of silently combining multiple tests.

## Read the sample output

The bundled CSV is a synthetic motor response. Run the JSON command above and look for these values (rounded here):

| Metric | Expected value |
| --- | ---: |
| Step timestamp | 1.00 s |
| 10–90% rise time | 0.87 s |
| Settling time with a 2% band | 1.40 s |
| Overshoot | 1.00% |

The step timestamp is measured from the start of the capture. Settling time is measured from the step at `time_s = 1.00`, so the default result corresponds to `time_s = 2.40` in the CSV.

```sh
python3 step_response_lab.py examples/sample.csv --settling-band 0.05 --json
```

With a 5% band, the response settles after **1.20 s**. The sample at `time_s = 2.20` has `output = 0.98`, and all later samples stay within 5% of the final output of `1.00`. The rise time and overshoot stay the same because changing the settling band only changes how settling time is measured.

## Metrics

- **Initial output:** mean output before the detected setpoint change.
- **Final output:** mean of the last 10% of post-step samples by default. Change the window with `--tail-fraction`.
- **10–90% rise time:** time between first crossings of 10% and 90% of the measured output change. Crossing times are linearly interpolated between samples. Missing crossings are reported as not reached.
- **Settling time:** first post-step sample after which all remaining samples lie within the selected fraction of the measured output change around the estimated final output. Set `--settling-band` (default 0.02) to change the band. It is reported as not settled if the capture never remains in the band.
- **Overshoot:** peak excursion beyond the estimated final output, relative to the measured output change. Rising and falling steps are both supported.

Example:

```sh
python3 step_response_lab.py capture.csv --settling-band 0.05 --tail-fraction 0.2
```

Use `--json` for a machine-readable report. The tool reports measurements in the units supplied by the capture; it does not infer units or normalize actuator-specific conventions.

## Scope and limitations

This is an educational analysis helper, not a controller, tuning recommendation, calibration tool, safety monitor, or compliance instrument. It assumes one setpoint step and estimates steady state from the tail of the supplied data. Noise, sensor quantization, filtering, time synchronization, sample duration, and the chosen tail window affect the result. It does not identify a plant model, calculate PID gains, or validate hardware safety. Review the raw capture and engineering context before using metrics in a design decision. No hardware, network service, or personal data is required.

## Development

```sh
python3 -m unittest discover -s tests -v
python3 step_response_lab.py examples/sample.csv --json
```

CI runs these commands on Python 3.10–3.13. The implementation uses only the Python standard library.

## License and provenance

MIT licensed; see [LICENSE](LICENSE). This project was prepared with AI assistance and includes synthetic example data. The example does not represent a measured motor or actuator.
