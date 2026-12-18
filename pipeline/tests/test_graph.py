import pytest

from himtrails_pipeline.graph import count_components, length_m, node_degrees, split_ways
from himtrails_pipeline.osm import Way

# Nodes 1 to 9 on a diagonal line; only their identity matters for splitting.
NODES = {n: (77.0 + n / 1000, 31.0 + n / 1000) for n in range(1, 10)}


def split(*node_lists):
    ways = [Way(i, tuple(ids), {"highway": "path"}) for i, ids in enumerate(node_lists, 1)]
    return split_ways(ways, NODES)


def ends(segments):
    return [(s.way_id, s.seq, s.from_node, s.to_node) for s in segments]


def test_way_without_junctions_stays_whole():
    segments = split([1, 2, 3])
    assert ends(segments) == [(1, 0, 1, 3)]
    assert segments[0].coordinates == (NODES[1], NODES[2], NODES[3])


def test_crossing_ways_are_both_split():
    assert ends(split([1, 2, 3], [4, 2, 5])) == [
        (1, 0, 1, 2),
        (1, 1, 2, 3),
        (2, 0, 4, 2),
        (2, 1, 2, 5),
    ]


def test_side_trail_splits_only_the_trail_it_joins():
    assert ends(split([1, 2, 3], [2, 4])) == [(1, 0, 1, 2), (1, 1, 2, 3), (2, 0, 2, 4)]


def test_ways_joined_end_to_end_are_not_split_further():
    segments = split([1, 2, 3], [3, 4, 5])
    assert ends(segments) == [(1, 0, 1, 3), (2, 0, 3, 5)]
    assert node_degrees(segments)[3] == 2


def test_closed_loop_is_one_segment():
    segments = split([1, 2, 3, 1])
    assert ends(segments) == [(1, 0, 1, 1)]
    assert node_degrees(segments) == {1: 2}


def test_way_that_loops_back_onto_itself_is_split_there():
    assert ends(split([1, 2, 3, 4, 2])) == [(1, 0, 1, 2), (1, 1, 2, 2)]


def test_repeated_and_single_node_ways():
    assert ends(split([1, 2, 2, 3])) == [(1, 0, 1, 3)]
    assert split([1, 1]) == []


def test_splitting_preserves_total_length():
    whole = split([1, 2, 3, 4, 5])
    parts = [s for s in split([1, 2, 3, 4, 5], [6, 3, 7]) if s.way_id == 1]
    assert len(parts) == 2
    assert sum(s.length_m for s in parts) == pytest.approx(whole[0].length_m)


def test_length_is_in_metres():
    # One minute of latitude near 31 degrees north is about 1848 m.
    assert length_m([(77.0, 31.0), (77.0, 31.0 + 1 / 60)]) == pytest.approx(1848, abs=1)


def test_bbox():
    assert split([3, 1, 2])[0].bbox == (*NODES[1], *NODES[3])


def test_count_components():
    assert count_components([]) == 0
    assert count_components(split([1, 2], [2, 3], [4, 5])) == 2
