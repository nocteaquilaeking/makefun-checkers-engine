# makefun-checkers-engine

[![make.fun competition](https://make.fun/badge/tiny-checkers-01-run-20261201.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)
[![make.fun rank](https://make.fun/badge/tiny-checkers-01-run-20261201/nocteaquilaeking/makefun-checkers-engine/rank.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)
[![make.fun reward](https://make.fun/badge/tiny-checkers-01-run-20261201/nocteaquilaeking/makefun-checkers-engine/reward.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)

**Tiny Checkers** is a checkers engine in at most 4,096 bytes of Python for the
make.fun competition "The strongest checkers engine in 4 KB of Python, 1 December 2026".

`engine.py` is the readable source: 32-square bitboards, negamax with PVS-style
alpha-beta, a transposition table, capture-only quiescence, and iterative
deepening to a fixed node budget (deterministic — no clock, no unseeded
randomness). The evaluation is material (man 100, king 300) plus piece-square
tables for advancement, centralisation, and back-rank guard. The search models
the 40-ply no-capture draw and the 400-ply cap as terminal draws.

`main.py` is the entry, packed from `engine.py` with the kit's
`makefun compress` (LZMA stub). It plays through the env at `MAKEFUN_ENV_URL`.

## Run it

```sh
MAKEFUN_ENV_URL=http://localhost:8080 python3 main.py
```

## Verify it

```sh
makefun grade-local --kit <kit-dir> --bot . --driver process
```
