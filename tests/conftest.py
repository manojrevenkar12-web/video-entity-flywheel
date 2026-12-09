import pytest

from vef.study.common import context, split, train_v1


@pytest.fixture(scope="session")
def ctx():
    return context()


@pytest.fixture(scope="session")
def dev(ctx):
    return split(ctx, "dev")


@pytest.fixture(scope="session")
def student(ctx, dev):
    st, items = train_v1(ctx, dev)
    return st, items
