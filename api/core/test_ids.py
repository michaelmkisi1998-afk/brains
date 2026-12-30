import time
from concurrent.futures import ThreadPoolExecutor

from core.database import new_id


def test_ids_sort_in_the_order_they_were_made() -> None:
    made = [new_id() for _ in range(20_000)]
    assert made == sorted(made)
    assert len(set(made)) == len(made)
    assert {(i.version, i.variant) for i in made} == {(7, "specified in RFC 4122")}
    assert abs((made[0].int >> 80) - time.time_ns() // 1_000_000) < 60_000


def test_ids_made_at_the_same_time_are_all_different() -> None:
    with ThreadPoolExecutor(8) as pool:
        waiting = [pool.submit(new_id) for _ in range(5000)]
        made = [w.result() for w in waiting]
    assert len(set(made)) == 5000
