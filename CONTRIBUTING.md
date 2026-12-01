# Contributing

Bug reports and focused improvements are welcome. For code changes, include a test that captures the behavior, keep the project dependency-free unless a clear need is discussed, and explain any changed metric semantics in the README.

Run the test suite with:

```sh
python3 -m unittest discover -s tests -v
```

This tool analyzes offline captures only. Contributions must not add hardware actuation, broker-like network execution, or claims of validated safety or tuning performance without a separate review and test plan.
