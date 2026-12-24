# Third-party notices

EX Bench depends on Sierra Research's tau2 runtime as a library. EX Bench does
not vendor tau2 source, and it does not copy tau2 retail, airline, telecom, or
other domain tasks or databases. It vendors the tau2 v2.0.0 English language
pack header at `data/tau2/multilingual/en/pack.yaml` so live runs can start
without a separate tau2 data checkout. That file is Copyright 2025 Sierra
Research and MIT licensed.

## tau2 / τ-bench 2.0

- Project: https://github.com/sierra-research/tau2-bench
- Pin used by this repository: tag `v2.0.0`, commit `989d3285ae669e49503324bdb9981bf14fccedeb`
- Licence: MIT
- Copyright: Copyright (c) 2025 Sierra Research

```
MIT License

Copyright (c) 2025 Sierra Research

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Original τ-bench

- Project: https://github.com/sierra-research/tau-bench
- Licence: MIT
- Copyright: Copyright (c) 2024 Sierra

EX Bench follows the evaluation design of τ-bench (DB-state comparison plus
required communication, and `pass^k`). No τ-bench source or task data is copied
into this repository.

## Package name note

The PyPI distribution named `tau2` is an unrelated magnetics package. Install
Sierra's runtime from the GitHub pin above, which is what `pyproject.toml`
already does.
