"""`present(x)`: the value a test knows is there, said so to the reader and to pyright.

A test reads a slot the code under test filled — `present(b.child).residence`, `present(re.search(…)).group(1)`.
Where the slot is empty the test fails on this assert, naming it, rather than on an `AttributeError` of `None`
further along."""


def present[T](value: T | None) -> T:
    assert value is not None, "the test expected a value here, and found None"
    return value
