import pytest

from bugscout.executors.browser import AppServer, BrowserActionExecutor, HttpController, HttpProbe
from bugscout.harness import EpisodeRunner


@pytest.fixture(scope="module")
def server():
    with AppServer() as s:
        yield s


@pytest.fixture(scope="module")
def browser_runner(server):
    bx = BrowserActionExecutor(server)
    r = EpisodeRunner(HttpController(server), bx, HttpProbe(server))
    yield r
    bx.close()
