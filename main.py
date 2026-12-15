"""Proof-gated pump.fun paper bot: hello/batch/orders per slot.

Entry only on strict evidence: a young curve (<=900 slots) with 5-25 SOL real
reserve, >=20 distinct buyers, creator bought >=0.8 SOL and never sold,
lifetime buy/sell volume >=3.2, and the last 100 slots showing >=1 SOL of
buys at >=1.2x sells. Stake is the 1%-of-reserve cap, at most 0.20 SOL, one
shot per mint, at most 5 positions. Exits: take profit +10%, stop -7%,
trailing arm +15% with 3% giveback, creator-sell veto, sell-pressure flip
while in profit, and a 900-slot time stop.
"""

import os
import sys
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vendor import makefun_bot  # noqa: E402

SOL = makefun_bot.LAMPORTS_PER_SOL
MIN_RESERVE = 5 * SOL
MAX_RESERVE = 25 * SOL
MIN_BUYERS = 20
MIN_CREATOR_BUY = 800_000_000
MIN_BUY_SELL_RATIO = 3.2
MAX_AGE_SLOTS = 900
FLOW_WINDOW = 100
MIN_FLOW_BUY = 1 * SOL
MIN_FLOW_RATIO = 1.2
MAX_STAKE = 200_000_000
MAX_POSITIONS = 5
TAKE_PROFIT = 0.10
STOP_LOSS = -0.07
TRAIL_ARM = 0.15
TRAIL_GIVEBACK = 0.03
TIME_STOP_SLOTS = 900
SELL_FEE_HAIRCUT = 0.9875
SLIPPAGE_BPS = 10_000


class Coin:
    __slots__ = ("creator", "created_slot", "buyers", "buy_vol", "sell_vol",
                 "creator_buy", "creator_sold", "flow", "tried")

    def __init__(self, creator, created_slot):
        self.creator = creator
        self.created_slot = created_slot
        self.buyers = set()
        self.buy_vol = 0
        self.sell_vol = 0
        self.creator_buy = 0
        self.creator_sold = False
        self.flow = deque()
        self.tried = False


coins = {}
entry_slot = {}
peak_ratio = {}
exiting = set()


def flow_sums(coin, slot):
    while coin.flow and coin.flow[0][0] <= slot - FLOW_WINDOW:
        coin.flow.popleft()
    buy = sum(x[1] for x in coin.flow)
    sell = sum(x[2] for x in coin.flow)
    return buy, sell


def observe(batch):
    touched = []
    for e in batch["events"]:
        mint = e["mint"]
        kind = e["event"]
        if kind == "CreateEvent":
            if mint not in coins:
                coins[mint] = Coin(e.get("creator") or e.get("user"), e["slot"])
            continue
        if kind != "TradeEvent":
            continue
        coin = coins.get(mint)
        if coin is None:
            coin = Coin(e.get("creator"), e["slot"])
            coins[mint] = coin
        amount = int(e.get("quote_amount") or e.get("sol_amount") or 0)
        user = e.get("user")
        if e.get("is_buy"):
            coin.buy_vol += amount
            if user:
                coin.buyers.add(user)
            if user and user == coin.creator:
                coin.creator_buy += amount
            coin.flow.append((e["slot"], amount, 0))
        else:
            coin.sell_vol += amount
            if user and user == coin.creator:
                coin.creator_sold = True
            coin.flow.append((e["slot"], 0, amount))
        touched.append(mint)
    return touched


def position_ratio(state, mint):
    pos = state.positions.get(mint)
    curve = state.curves.get(mint)
    if pos is None or curve is None or pos.cost_lamports <= 0:
        return None
    if curve.virtual_token_reserves <= 0 or curve.virtual_quote_reserves <= 0:
        return None
    value = pos.token_amount * curve.virtual_quote_reserves / curve.virtual_token_reserves
    return value * SELL_FEE_HAIRCUT / pos.cost_lamports - 1.0


def exit_orders(state, slot):
    orders = []
    for mint in list(state.positions):
        if mint in exiting:
            continue
        ratio = position_ratio(state, mint)
        if ratio is None:
            continue
        if mint not in entry_slot:
            entry_slot[mint] = slot
            peak_ratio[mint] = ratio
        peak_ratio[mint] = max(peak_ratio.get(mint, ratio), ratio)
        coin = coins.get(mint)
        reason = False
        if ratio >= TAKE_PROFIT:
            reason = True
        elif ratio <= STOP_LOSS:
            reason = True
        elif peak_ratio[mint] >= TRAIL_ARM and ratio <= peak_ratio[mint] - TRAIL_GIVEBACK:
            reason = True
        elif coin is not None and coin.creator_sold:
            reason = True
        elif slot - entry_slot[mint] >= TIME_STOP_SLOTS:
            reason = True
        elif ratio > 0 and coin is not None:
            fbuy, fsell = flow_sums(coin, slot)
            if fsell >= 300_000_000 and fsell >= 1.2 * max(fbuy, 1):
                reason = True
        if reason:
            orders.append({"side": "sell", "mint": mint,
                           "token_amount": state.positions[mint].token_amount,
                           "max_slippage_bps": SLIPPAGE_BPS})
            exiting.add(mint)
    for mint in list(exiting):
        if mint not in state.positions and not any(
                p.order["mint"] == mint for p in state.pending.values()):
            exiting.discard(mint)
            entry_slot.pop(mint, None)
            peak_ratio.pop(mint, None)
    return orders


def entry_candidate(state, mint, slot):
    coin = coins.get(mint)
    curve = state.curves.get(mint)
    if coin is None or curve is None or curve.complete or coin.tried:
        return 0
    if mint in state.positions:
        return 0
    reserve = curve.real_quote_reserves
    if reserve < MIN_RESERVE or reserve > MAX_RESERVE:
        return 0
    if coin.created_slot is None or slot - coin.created_slot > MAX_AGE_SLOTS:
        return 0
    if len(coin.buyers) < MIN_BUYERS:
        return 0
    if coin.creator_buy < MIN_CREATOR_BUY or coin.creator_sold:
        return 0
    if coin.sell_vol > 0 and coin.buy_vol < MIN_BUY_SELL_RATIO * coin.sell_vol:
        return 0
    fbuy, fsell = flow_sums(coin, slot)
    if fbuy < MIN_FLOW_BUY or fbuy < MIN_FLOW_RATIO * fsell:
        return 0
    cap = state.max_buy_lamports(mint)
    stake = min(cap, MAX_STAKE)
    if stake < 10_000_000:
        return 0
    return stake


def on_batch(state, batch):
    slot = batch["slot"]
    touched = observe(batch)
    orders = exit_orders(state, slot)
    caps = state.hello["caps"]
    room = min(MAX_POSITIONS, caps["max_open_positions"]) - state.committed_position_count()
    free = state.free_cash_lamports()
    tx = state.tx_fee_lamports()
    seen = set()
    for mint in touched:
        if room <= 0 or len(orders) >= caps["max_orders_per_batch"]:
            break
        if mint in seen:
            continue
        seen.add(mint)
        stake = entry_candidate(state, mint, slot)
        if stake <= 0 or free < stake + tx:
            continue
        coins[mint].tried = True
        orders.append({"side": "buy", "mint": mint, "quote_lamports": stake,
                       "max_slippage_bps": SLIPPAGE_BPS})
        free -= stake + tx
        room -= 1
    if slot % 500 == 0:
        for mint in list(coins):
            coin = coins[mint]
            if (coin.created_slot is not None and slot - coin.created_slot > 2000
                    and mint not in state.positions):
                del coins[mint]
    return orders[: caps["max_orders_per_batch"]]


if __name__ == "__main__":
    try:
        makefun_bot.run(on_batch)
    except makefun_bot.ProtocolError as exc:
        # No harness attached (stdin already at EOF before hello): exit
        # cleanly. Once hello arrives, protocol errors still propagate.
        if str(exc) != "input ended before hello":
            raise
