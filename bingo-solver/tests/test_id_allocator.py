from bingo_solver.boards.id_allocator import IdAllocator


def test_allocates_single_letters_then_double_letters():
    allocator = IdAllocator()
    ids = [allocator.allocate() for _ in range(28)]
    assert ids[:26] == [chr(ord("A") + i) for i in range(26)]
    assert ids[26] == "AA"
    assert ids[27] == "AB"


def test_supports_at_least_fifty_unique_ids():
    allocator = IdAllocator()
    ids = [allocator.allocate() for _ in range(50)]
    assert len(set(ids)) == 50


def test_released_id_is_reused_before_new_ones():
    allocator = IdAllocator()
    a, b, c = allocator.allocate(), allocator.allocate(), allocator.allocate()
    allocator.release(b)
    reused = allocator.allocate()
    assert reused == b
    fresh = allocator.allocate()
    assert fresh not in {a, b, c}


def test_peek_next_matches_next_allocate():
    allocator = IdAllocator()
    allocator.allocate()
    assert allocator.peek_next() == allocator.allocate()
