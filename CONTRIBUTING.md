# Contributing to SciTeX EDA

Thank you for your interest in contributing to SciTeX EDA. This guide covers
the process for reporting issues, suggesting features, and submitting code.

## Contributor License Agreement

Before your first contribution can be merged, you must agree to the
[SciTeX CLA](CLA.md). This is a one-time process. The CLA ensures that:

- You retain copyright of your work.
- The project can continue to offer dual licensing (free for researchers,
  commercial for enterprises).

See [CLA.md](CLA.md) for full details.

## Reporting Issues

- Search [existing issues](https://github.com/scitex-ai/scitex-eda/issues)
  before opening a new one.
- Include the output of `scitex-eda toolchain check`, the frozen requirements
  file and `run.log`; if possible the whole run folder.
- Specify your Python version and `scitex-eda` version.

## Development Setup

```bash
git clone git@github.com:scitex-ai/scitex-eda.git
cd scitex-eda
python -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest
```

## Code Style

- Follow existing conventions in the codebase.
- Use `_` prefix for internal/private modules; mirror them in
  `tests/scitex_eda/test__<module>.py`.
- Tests: descriptive name, Arrange / Act / Assert comments, one assertion,
  no mocks: parsers are tested on files the real programs wrote.

## Pull Request Process

1. Write tests for new functionality.
2. Run the test suite and confirm all tests pass.
3. Open a PR targeting `main` with a clear description.
4. The CLA bot will check your CLA status on your first PR.

## License

By contributing, you agree to the terms of the [CLA](CLA.md), which includes
licensing under AGPL-3.0 (see [LICENSE](LICENSE)) and the dual-licensing
provisions described therein.
