import pytest
from cloud_worker import cycle
def test_empty_worker(tmp_path):
    assert cycle(str(tmp_path),send=lambda x:False)==[]
def test_dashboard_runtime(tmp_path,monkeypatch):
    pytest.importorskip('streamlit')
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv('WHALE_DATA_DIR',str(tmp_path))
    app=AppTest.from_file('dashboard.py').run(timeout=30)
    assert not app.exception
    app.sidebar.radio[0].set_value('Paper portfolio').run(timeout=30)
    assert not app.exception
