from haechi.seeding import derive_rng, derive_seed


def test_stable_across_calls() -> None:
    assert derive_seed(42, "a", 1) == derive_seed(42, "a", 1)
    # Pinned value: changing the derivation would silently change every generated case.
    assert derive_seed(42, "canaries", "records") == 13387371654540473311


def test_parts_matter() -> None:
    assert derive_seed(42, "a") != derive_seed(42, "b")
    assert derive_seed(42, "a", "b") != derive_seed(42, "ab")
    assert derive_seed(1) != derive_seed(2)


def test_rng_reproducible() -> None:
    assert [derive_rng(7, "x").random() for _ in range(3)] == [
        derive_rng(7, "x").random() for _ in range(3)
    ]
