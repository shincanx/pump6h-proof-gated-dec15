# Pump.fun 6H Proof-Gated Paper Bot

[![make.fun · u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815)
[![rank](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815/shincanx/pump6h-proof-gated-dec15/rank.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815)
[![reward](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815/shincanx/pump6h-proof-gated-dec15/reward.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815)


Deterministic paper-trading bot for the make.fun bounty
[Pump.fun 6H Paper Sprint (Dec 15)](https://make.fun/c/u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815).

Entry only on strict evidence: a young curve (<=900 slots) with 5-25 SOL real
reserve, at least 20 distinct buyers, creator bought at least 0.8 SOL and
never sold, lifetime buy/sell volume at least 3.2, and the last 100 slots
showing at least 1 SOL of buys at 1.2x sells. Stake is the 1%-of-reserve cap,
at most 0.20 SOL, one shot per mint, at most 5 positions. Exits: take profit
+10%, stop -7%, trailing arm +15% with 3% giveback, creator-sell veto,
sell-pressure flip while in profit, and a 900-slot time stop.

Python standard library only; `vendor/makefun_bot.py` is the kit's replay shim.
