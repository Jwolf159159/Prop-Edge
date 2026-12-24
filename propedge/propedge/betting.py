"""Prices, expected value and stake size."""
from .config import KELLY_FRACTION, MAX_UNITS, UNIT


def cost_kalshi(cents):
    """All-in cost of a $1 contract, trading fee included. Price in cents."""
    c = cents / 100
    return c + 0.07 * c * (1 - c)


def price_from_cost(cost, venue):
    """Worst price to accept for a given all-in cost."""
    if venue == "kalshi":
        return ((1.07 - (1.07 ** 2 - 0.28 * cost) ** .5) / 0.14) * 100
    return -100 * cost / (1 - cost) if cost >= .5 else 100 * (1 - cost) / cost


def cost_american(odds):
    return 100 / (odds + 100) if odds > 0 else -odds / (-odds + 100)


def fair_prob(price, other, venue):
    """Market's chance for our side with the bookmaker's cut removed."""
    imp = (lambda x: x / 100) if venue == "kalshi" else cost_american
    if other is not None:
        a, b = imp(price), imp(other)
        return a / (a + b)
    # Only one side known: assume a typical 4.5% sportsbook cut, none on an exchange price
    return imp(price) if venue == "kalshi" else imp(price) / 1.045


def evaluate(p_model, price, other=None, venue="kalshi", weight=0.5, min_ev=0.03, fair=None):
    if venue == "kalshi" and not 0 < price < 100:
        raise ValueError("Kalshi prices are in cents, between 1 and 99")
    if venue == "american" and abs(price) < 100:
        raise ValueError("American odds are +100 or more, or -100 or less")
    fair = fair_prob(price, other, venue) if fair is None else fair
    cost = cost_kalshi(price) if venue == "kalshi" else cost_american(price)
    p = fair + weight * (p_model - fair)
    ev = p / cost - 1
    stake = max(0.0, KELLY_FRACTION * (p - cost) / (1 - cost)) / UNIT
    ok = ev >= min_ev
    return dict(model=p_model, market_fair=fair, final=p, cost=cost, ev=ev, qualifies=ok,
                units=min(stake, MAX_UNITS) if ok else 0.0, max_price=price_from_cost(p / (1 + min_ev), venue), venue=venue)
