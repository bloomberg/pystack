import sys
import sysconfig
from pathlib import Path

import pytest

from pystack.engine import get_process_threads
from tests.utils import spawn_child_process

TEST_DUPLICATE_SYMBOLS_FILE = Path(__file__).parent / "ctypes_program.py"
TEST_LIBPYTHON_LOADED_FILE = Path(__file__).parent / "libpython_loaded_program.py"


def test_duplicate_pyruntime_symbol_handling(tmpdir):
    """Test that pystack correctly handles duplicate _PyRuntime symbols.

    This can occur when ctypes uses libffi to dlopen the Python binary
    in order to create a trampoline (which it only does if the Python binary
    was statically linked against libpython).
    """
    # GIVEN
    with spawn_child_process(
        sys.executable, TEST_DUPLICATE_SYMBOLS_FILE, tmpdir
    ) as child_process:
        # WHEN
        threads = list(get_process_threads(child_process.pid, stop_process=True))

    # THEN
    # We should have successfully resolved threads without "Invalid address" errors
    assert threads is not None
    assert len(threads) > 0

    # Verify we can get stack traces (which requires correct _PyRuntime)
    for thread in threads:
        # Just ensure we can get frames without crashing
        frames = list(thread.frames)
        # The main thread should have at least one frame
        if thread.tid == child_process.pid:
            assert len(frames) > 0


def test_uninitialized_libpython_is_ignored(tmpdir, monkeypatch):
    """A statically linked interpreter can also have a libpython loaded.

    For example, an extension module may be linked against libpython. The runtime
    in that library is never initialized, so the executable's own must be used.
    """
    # GIVEN
    if sys.version_info < (3, 11):
        pytest.skip("The .PyRuntime section was added in Python 3.11")
    if "libpython" in Path("/proc/self/maps").read_text():
        pytest.skip("The interpreter is not statically linked")

    libdir = Path(sysconfig.get_config_var("LIBDIR"))
    name = sysconfig.get_config_var("INSTSONAME")
    multiarch = sysconfig.get_config_var("MULTIARCH") or ""
    candidates = [libdir / name, libdir / multiarch / name]
    libpython = next((path for path in candidates if path.is_file()), None)
    if libpython is None or ".so" not in name:
        pytest.skip("No shared libpython is installed")
    monkeypatch.setenv("LIBPYTHON_PATH", str(libpython))

    with spawn_child_process(
        sys.executable, TEST_LIBPYTHON_LOADED_FILE, tmpdir
    ) as child_process:
        # WHEN
        threads = list(get_process_threads(child_process.pid, stop_process=True))

    # THEN
    functions = [frame.code.scope for thread in threads for frame in thread.frames]
    assert "first_func" in functions
    assert "second_func" in functions
