import itertools
import random

import pytest

from forge_api.core.errors import InvalidTransition
from forge_api.modules.integration.dispatcher import backoff_seconds
from forge_api.modules.orders.models import OrderStatus
from forge_api.modules.orders.service import ORDER_TRANSITIONS, assert_order_transition
from forge_api.modules.quotes.models import QuoteStatus
from forge_api.modules.quotes.service import QUOTE_TRANSITIONS, assert_quote_transition

QS = [s.value for s in QuoteStatus]
OS = [s.value for s in OrderStatus]
ALLOWED_Q = {("draft", "submitted"), ("submitted", "under_review"), ("under_review", "approved"),
             ("under_review", "rejected"), ("approved", "converted")}


@pytest.mark.parametrize("a,b", list(itertools.product(QS, QS)))
def test_quote_transition_matrix_is_exactly_the_specified_workflow(a, b):
    if (a, b) in ALLOWED_Q:
        assert_quote_transition(a, b)
    else:
        with pytest.raises(InvalidTransition):
            assert_quote_transition(a, b)


def test_every_quote_status_is_covered():
    assert set(QUOTE_TRANSITIONS) == set(QS)


def test_terminal_order_states_have_no_exits():
    for terminal in ("delivered", "cancelled"):
        for target in OS:
            with pytest.raises(InvalidTransition):
                assert_order_transition(terminal, target)
    assert set(ORDER_TRANSITIONS) == set(OS)


def test_orders_cannot_move_backwards():
    for a, b in [("shipped", "processing"), ("processing", "confirmed"), ("delivered", "shipped")]:
        with pytest.raises(InvalidTransition):
            assert_order_transition(a, b)


def test_backoff_is_exponential_bounded_and_jittered():
    seq = [backoff_seconds(n, base=2, cap=60, jitter=0) for n in range(1, 10)]
    assert seq[:5] == [2, 4, 8, 16, 32] and max(seq) == 60
    rng = random.Random(1)
    for n in range(1, 12):
        v = backoff_seconds(n, base=2, cap=60, jitter=0.2, rng=rng)
        raw = min(60, 2 * 2 ** (n - 1))
        assert raw * 0.8 - 1e-9 <= v <= min(60, raw * 1.2) + 1e-9
