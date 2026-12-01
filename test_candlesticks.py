import pandas as pd
from candlestick_patterns import detect
from market_structure import structure
from pattern_backtester import events,walk_forward
from signal_engine import combined_score

def sample():
    return pd.DataFrame({'open':[10,10,10,10,10,10,10,10],'high':[11]*8,'low':[9]*8,'close':[10]*8})

def test_patterns_and_prefix():
    d=sample()
    for mode in ('classic','crypto'):
        a=detect(d,mode)
        assert len(a.columns)==30
        assert a.doji.all()
        pd.testing.assert_frame_equal(a.iloc[:5],detect(d.iloc[:5],mode))

def test_structure():
    d=sample()
    assert structure(d,3).support.iloc[3]==9
    assert structure(d,3).resistance.iloc[3]==11

def test_score():
    assert combined_score({})['blocked']
    assert combined_score({'security':True,'whale':True})['score']==25
    assert combined_score({'security':True},True)['blocked']

def test_backtest_boundaries():
    d=sample()
    assert events(d,hold=10).empty
    assert walk_forward(d,train=4,test=2,hold=1)==[{'start':4,'end':6,'selected':[],'results':[]},{'start':6,'end':8,'selected':[],'results':[]}]
