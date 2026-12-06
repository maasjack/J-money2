"""Run with python3 tests/auth.py. Only temporary NAS stores are used."""
import importlib.util
import json
from pathlib import Path
import tempfile

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('auth', root / 'goldnest/app/server/auth.py')
auth = importlib.util.module_from_spec(spec)
spec.loader.exec_module(auth)

assert auth.network_key('192.168.1.20') == '192.168.1.0/24'
assert auth.network_key('::ffff:192.168.1.20') == '192.168.1.0/24'
assert auth.network_key('240e:3b0:123:456::1') == '240e:3b0:123:456::/64'
assert auth.network_key('not-an-ip') == 'unknown'
print('PASS network_key normalizes IPv4, IPv4-mapped IPv6, IPv6 /64 and invalid IPs')


class Clock:
    def __init__(self, now=1_700_000_000.0):
        self.now = now

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


with tempfile.TemporaryDirectory() as directory:
    clock = Clock()
    store = auth.AuthStore(directory, clock=clock)
    net_a = auth.network_key('192.168.1.20')
    net_a2 = auth.network_key('192.168.1.99')
    net_b = auth.network_key('10.0.0.5')

    assert store.status('', net_a)['pinSet'] is False
    assert store.setup('12a4', '', net_a)[1] == 400
    assert store.setup('12345', '', net_a)[1] == 400
    res, status = store.setup('2580', '', net_a, 'browser-a')
    assert status == 200 and res['ok'] and res['token']
    token_a = res['token']
    assert store.setup('9999', '', net_a)[1] == 409

    assert store.authorize(token_a, net_a) is True
    assert store.authorize(token_a, net_a2) is True
    assert store.authorize(token_a, net_b) is False
    assert store.authorize('wrong-token', net_a) is False
    print('PASS PIN setup validation, network scoping and duplicate setup rejection')

    for attempt in range(4):
        bad_res, bad_status = store.verify('0000', '', net_b)
        assert bad_status == 403 and str(4 - attempt) in bad_res['error']
    lock_res, lock_status = store.verify('0000', '', net_b)
    assert lock_status == 429 and lock_res['lockedSeconds'] == 60
    assert store.verify('2580', '', net_b)[1] == 429

    # 6th consecutive failure doubles lockout to 120s
    clock.advance(61)
    lock_res2, lock_status2 = store.verify('0000', '', net_b)
    assert lock_status2 == 429 and lock_res2['lockedSeconds'] == 120

    # Correct PIN after lockout succeeds and resets failure count
    clock.advance(121)
    ok_res, ok_status = store.verify('2580', '', net_b, 'browser-b')
    assert ok_status == 200 and ok_res['token']
    token_b = ok_res['token']
    assert store.load()['failures'] == 0

    # After reset, 5 failures again locks for 60s
    for _ in range(4):
        assert store.verify('1111', '', net_b)[1] == 403
    assert store.verify('1111', '', net_b) == ({'ok': False, 'error': 'PIN 错误次数过多，已锁定 60 秒', 'lockedSeconds': 60}, 429)
    clock.advance(61)
    token_b = store.verify('2580', token_b, net_b, 'browser-b')[0]['token']
    print('PASS brute-force lockout, doubling backoff, lock enforcement during cooldown and reset')

    # Idle expiry after 31 days
    clock.advance(31 * 86400)
    assert store.authorize(token_a, net_a) is False
    token_a = store.verify('2580', '', net_a, 'browser-a')[0]['token']
    token_b = store.verify('2580', '', net_b, 'browser-b')[0]['token']
    assert store.authorize(token_a, net_a) and store.authorize(token_b, net_b)

    # Change PIN invalidates other devices
    chg_res, chg_status = store.change('2580', '1357', token_a, net_a, 'browser-a')
    assert chg_status == 200 and chg_res['token']
    token_a = chg_res['token']
    assert store.authorize(token_a, net_a) is True
    assert store.authorize(token_b, net_b) is False

    # Re-verify device B and test forget_others
    token_b = store.verify('1357', '', net_b, 'browser-b')[0]['token']
    assert store.status(token_a, net_a)['deviceCount'] == 2
    fg_res, fg_status = store.forget_others(token_a, net_a)
    assert fg_status == 200 and fg_res['removed'] == 1
    assert store.authorize(token_a, net_a) is True
    assert store.authorize(token_b, net_b) is False
    print('PASS 30-day idle expiry, PIN change revocation and forget-other-devices')

    # Corrupt security file raises ValueError instead of silently resetting
    Path(store.path).write_text('{corrupt-json', encoding='utf-8')
    try:
        store.load()
        raise AssertionError('corrupt security.json was accepted')
    except ValueError:
        pass
    print('PASS corrupt security.json fails loudly without resetting')
