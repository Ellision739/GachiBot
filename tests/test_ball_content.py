from strings.ball import POOLS
from strings.phrases import SHAR_PHRASES


def test_catalog():
    replies = [line for pool in POOLS.values() for line in pool]
    assert len(set(replies)) == len(replies) >= 597
    assert min(map(len, POOLS.values())) >= 16
    assert set(SHAR_PHRASES) <= set(POOLS)
    assert set(POOLS["почему"]).isdisjoint(POOLS["зачем"])
    for key, lines in POOLS.items():
        for line in lines:
            assert line.strip() and len(line) < 1000
            assert ("{name}" in line) == (key == "кто из нас")
            line.format(name="Test")
