from datetime import datetime

from market_sessions import sessions
from watchlists import watchlists


def test_calendar_sessions():
    def at(cron, stamp):
        return sessions(cron, datetime.fromisoformat(stamp + '+00:00'))
    assert at('0 0 * * *', '2026-12-02T00:03') == ['Crypto daily close', 'XKRX', 'XTKS']
    assert at('0 0 * * *', '2026-12-05T00:03') == ['Crypto daily close']
    assert at('0 1 * * 1-5', '2026-12-02T01:03') == []
    assert at('30 1 * * 1-5', '2026-12-02T01:33') == ['XHKG']
    assert at('0 8 * * 1-5', '2026-12-02T08:03') == ['XLON', 'XETR']
    for stamp in ('2026-07-08T13:33', '2026-12-02T14:33'):
        assert at('30 9 * * 1-5', stamp) == ['XNYS', 'XTSE']
    assert at('30 9 * * 1-5', '2026-11-26T14:33') == ['XTSE']


def test_watchlists_show_crypto_without_trades_and_only_flag_measured_volume():
    tabs = watchlists({'generated_at': 'today', 'results': [
        {'asset': 'crypto:Kraken:ETH:USD', 'error': 'FeedUnavailable'},
        {'asset': 'etf:NASDAQ:QQQ:USD', 'technical': {'volume_vs_prior_20': 1.5, 'high_volume': True}},
        {'asset': 'index:KRX:^KS11:KRW'},
    ]})
    assert tabs['BotCrypto'][1][10] == 'FeedUnavailable'
    assert tabs['BotMarkets'][2][7] == 'N/A'
    assert [row[0] for row in tabs['BotHighVolume'][1:]] == ['QQQ']
