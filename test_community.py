from community_scan import UNIVERSE
def test_universe():
    assert len({a.key for a,s in UNIVERSE})==len(UNIVERSE)
    assert {'equity','crypto','commodity_spot'}<={a.kind for a,s in UNIVERSE}
def test_public_app():
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file('community_app.py').run(timeout=30)
    assert not app.exception
