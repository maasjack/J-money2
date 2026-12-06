"""Run with python3 tests/metals-persistence.py. Only temporary NAS stores are used."""
import base64
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import threading
import time
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('metals', root / 'goldnest/app/server/metals.py')
metals = importlib.util.module_from_spec(spec)
spec.loader.exec_module(metals)

with tempfile.TemporaryDirectory() as directory:
    store = metals.MetalStore(directory)
    blank = store.response()['data']
    assert blank['items'] == [] and not Path(store.path).exists()
    def change(action, **fields):
        response, status = store.mutate({'revision': store.load()['revision'], 'action': action, **fields})
        assert status == 200, response
        return response['data']
    for name, material, weight in [('手镯', 'Au999', '30'), ('项链', 'Au750', '10'), ('戒指', 'Pt950', '5')]:
        change('upsert', item={'name': name, 'material': material, 'weight': weight, 'holder': '小林'})
    state = store.load()
    assert all(i['valueCents'] is None for i in state['snapshots'][-1]['items'])
    stamp = metals.timestamp()
    state['quotes'] = {s: metals.validate_quote(s, {'symbol': s, 'currency': 'CNY', 'price': str(metals.TROY_GRAMS*p), 'updatedAt': stamp}) for s, p in [('XAU',800),('XPT',300)]}
    store.write(state)
    state = store.response()['data']
    assert [i['valueCents'] for i in state['snapshots'][-1]['items']] == [2397600,600000,142500]
    assert sum(i['valueCents'] for i in state['snapshots'][-1]['items']) == 3140100
    print('PASS item creation, missing prices, independent gold/platinum and decimal valuation')

    original = Path(store.path).read_bytes()
    for weight in ['0', '-1', 'NaN', 'Infinity', '0.0001']:
        try:
            change('upsert', item={'name':'bad','material':'Au999','weight':weight})
            raise AssertionError('invalid weight accepted')
        except ValueError: pass
        assert Path(store.path).read_bytes() == original
    response, status = store.mutate({'revision':0, 'action':'delete', 'id':state['items'][0]['id']})
    assert status == 409 and Path(store.path).read_bytes() == original
    print('PASS invalid inputs and stale revisions cannot change the file')

    bracelet = state['items'][0]
    state = change('status', id=bracelet['id'], status='sold', proceeds='24000')
    assert sum(i['valueCents'] for i in state['snapshots'][-1]['items']) == 742500
    change('status', id=bracelet['id'], status='held')
    change('delete', id=bracelet['id'])
    change('restore', id=bracelet['id'])
    backup = store.load()
    change('import', backup=backup)
    invalid = copy.deepcopy(backup)
    invalid['snapshots'][0]['items'][0]['id']='missing'
    try:
        change('import', backup=invalid)
        raise AssertionError('broken backup accepted')
    except ValueError: pass
    assert store.load()['items'] == backup['items']
    assert metals.MetalStore(directory).response()['data']['items'] == backup['items']
    print('PASS sale, deletion, restore, backup validation and restart persistence')

    older = copy.deepcopy(store.load())
    with patch.object(metals, 'today', return_value='2099-01-02'):
        store.response()
    state = store.load()
    assert state['snapshots'][0] == older['snapshots'][0]
    store.write(older)
    print('PASS later valuations preserve previous dated snapshots')

    started, finish = threading.Event(), threading.Event()
    class QuoteResponse:
        def __init__(self, symbol): self.symbol=symbol
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def read(self):
            started.set(); finish.wait(3)
            return json.dumps({'symbol':self.symbol,'currency':'CNY','price':str(metals.TROY_GRAMS*900),'updatedAt':stamp}).encode()
    calls=[]
    def fake_open(request, timeout):
        symbol=request.full_url.split('/')[-2];calls.append(symbol)
        return QuoteResponse(symbol)
    with patch.object(metals, 'urlopen', fake_open):
        revision=store.load()['revision']
        assert store.refresh()['refreshing']
        started.wait(1)
        assert store.refresh()['refreshing']
        modified=dict(store.load()['items'][0],weight='31')
        change('upsert', item=modified)
        finish.set()
        for _ in range(100):
            if not store.refreshing: break
            time.sleep(.02)
    assert not store.refreshing and calls == ['XAU','XPT']
    state=store.load()
    assert state['items'][0]['weight'] == '31' and state['revision'] == revision+1
    assert state['snapshots'][-1]['items'][0]['valueCents'] == 2787210
    print('PASS refresh is deduplicated and preserves edits made during network fetch')

    store.last_attempt=None
    prices=copy.deepcopy(state['quotes'])
    with patch.object(metals,'urlopen',side_effect=OSError('offline')):
        store.refresh()
        for _ in range(100):
            if not store.refreshing: break
            time.sleep(.02)
    assert store.load()['quotes']['XAU']['price'] == prices['XAU']['price']
    assert store.load()['quotes']['XAU']['error']
    print('PASS failed refresh retains valid price and original quote time')

    csv='id,date,account,balance\n\n#MEMBERS\n[{"name":"小林"}]\n#SILENT\n[]'
    updated=csv.replace('小林','小张')
    assert store.save_ledger(csv,updated,{'from':'小林','to':'小张'})
    assert all(i['holder']=='小张' for i in store.load()['items'])
    assert Path(store.ledger).read_text()==updated
    next_state=store.load()
    for item in next_state['items']: item['holder']=''
    next_csv=updated.replace('[{"name":"小张"}]','[]')
    metals.atomic_write(store.journal,json.dumps({'ledger':next_csv,'metals':next_state}))
    restarted=metals.MetalStore(directory)
    assert all(i['holder']=='' for i in restarted.load()['items'])
    assert Path(store.ledger).read_text()==next_csv and not Path(store.journal).exists()
    print('PASS member rename and interrupted cross-file save recovery')

# Regression: purchase dates and holdings determine comparison periods. Historical
# quote snapshots must not gate or price the comparison.
gold = {'id': 'gold', 'name': '手镯', 'material': 'Au999', 'weight': '30',
        'holder': '', 'purchaseDate': '2020-05-01', 'cost': None, 'note': '',
        'status': 'held', 'deleted': False, 'createdAt': '2026-11-14T03:00:00Z',
        'updatedAt': '2026-11-14T03:00:00Z', 'events': []}
platinum = dict(gold, id='platinum', name='戒指', material='Pt950', weight='5', purchaseDate='2026-10-20')
fixture = {'items': [gold, platinum], 'quotes': {
    'XAU': {'price': str(metals.TROY_GRAMS*800)},
    'XPT': {'price': str(metals.TROY_GRAMS*300)}},
    'trackingStart': '2026-11-14', 'snapshots': []}
def at(state, date):
    earlier = [entry for entry in metals.reference_history(state) if entry['date'] <= date]
    return earlier[-1] if earlier else {'cents': 0, 'missing': 0}
assert at(fixture, '2020-04-30')['cents'] == 0
assert at(fixture, '2020-05-01')['cents'] == 2397600
assert at(fixture, '2026-10-01')['cents'] == 2397600
assert at(fixture, '2026-11-14')['cents'] == 2540100
fixture['quotes']['XAU']['price'] = str(metals.TROY_GRAMS*900)
assert at(fixture, '2026-10-01')['cents'] == 2697300
assert at(fixture, '2026-11-14')['cents'] - at(fixture, '2026-10-01')['cents'] == 142500
fixture['snapshots'] = [{'date': '2026-10-01', 'items': [{'id': 'gold', 'valueCents': 1}]}]
assert at(fixture, '2026-10-01')['cents'] == 2697300
print('PASS backdated purchases work immediately; the same current quote reprices both periods and ignores old quote snapshots')

gold['events'] = [{'action': 'sold', 'at': '2026-09-30T17:00:00Z'},
                  {'action': 'held', 'at': '2026-10-10T00:00:00Z'}]
assert at(fixture, '2026-09-30')['cents'] == 2697300
assert at(fixture, '2026-10-01')['cents'] == 0
assert at(fixture, '2026-10-10')['cents'] == 2697300
gold['events'].append({'action': 'edit', 'at': '2026-11-01T00:00:00Z', 'before': metals.item_fields(gold)})
gold['weight'] = '31'
assert at(fixture, '2026-10-10')['cents'] == 2697300
assert at(fixture, '2026-11-14')['cents'] == 2787210+142500
gold['deleted'] = True
assert at(fixture, '2026-10-10')['cents'] == 0
gold['deleted'] = False
gold['purchaseDate'] = ''
assert at(fixture, '2026-11-13')['cents'] == 142500
assert at(fixture, '2026-11-14')['cents'] == 2787210+142500
fixture['quotes'].pop('XPT')
assert at(fixture, '2026-10-19')['missing'] == 0
assert at(fixture, '2026-10-20')['missing'] == 1
print('PASS Beijing dates, sale/restore transitions, quantity edits, deletion, missing purchase dates and missing current quotes')

with tempfile.TemporaryDirectory() as directory, patch.object(metals, 'today', return_value='2026-11-14'):
    store = metals.MetalStore(directory)
    future = dict(gold, id='future', purchaseDate='2027-01-01', events=[])
    state = {'version': 1, 'revision': 1, 'trackingStart': '2026-11-14',
             'items': [future], 'quotes': copy.deepcopy(fixture['quotes']), 'snapshots': []}
    store.write(state)
    response = store.response()
    assert response['data']['snapshots'][-1]['items'] == []
    assert at(state, '2026-11-14')['cents'] == 0
    assert at(state, '2027-01-01')['cents'] == 2787210
    future['purchaseDate'] = '2020-05-01'
    future['events'].append({'at': '2026-11-14T03:00:00Z', 'action': 'edit',
                             'before': dict(metals.item_fields(future), purchaseDate='2027-01-01')})
    store.write(state)
    response = store.response()
    assert response['data']['snapshots'][-1]['items'][0]['valueCents'] == 2787210
    assert response['history'][0] == {'date': '2020-05-01', 'cents': 2787210, 'missing': 0}
    assert at(state, '2026-10-01')['cents'] == 2787210
print('PASS future purchases are excluded until acquired; purchase-date corrections immediately rebuild current and past holdings')

with tempfile.TemporaryDirectory() as directory:
    store = metals.MetalStore(directory)
    created, status = store.mutate({'revision': 0, 'action': 'upsert', 'item': {'name': '金条', 'material': 'Au999', 'weight': '50', 'purchaseDate': '2026-11-01'}})
    assert status == 200
    item_before = copy.deepcopy(created['data']['items'][0])
    history_before = copy.deepcopy(created['history'])
    jpeg_bytes = b'\xff\xd8\xff\xe0' + b'\x00' * 64 + b'\xff\xd9'
    jpeg_b64 = base64.b64encode(jpeg_bytes).decode('ascii')

    # Add up to 2 photos; reject 3rd and mismatched magic bytes
    res1, st1 = store.mutate({'revision': created['data']['revision'], 'action': 'photo-add', 'id': item_before['id'], 'photo': {'type': 'image/jpeg', 'data': jpeg_b64}})
    assert st1 == 200
    res2, st2 = store.mutate({'revision': res1['data']['revision'], 'action': 'photo-add', 'id': item_before['id'], 'photo': {'type': 'image/jpeg', 'data': jpeg_b64}})
    assert st2 == 200
    item_after = res2['data']['items'][0]
    assert len(item_after['photos']) == 2
    assert item_after['updatedAt'] == item_before['updatedAt']
    assert item_after['events'] == item_before['events']
    assert res2['history'] == history_before

    try:
        store.mutate({'revision': res2['data']['revision'], 'action': 'photo-add', 'id': item_before['id'], 'photo': {'type': 'image/jpeg', 'data': jpeg_b64}})
        raise AssertionError('3rd photo accepted')
    except ValueError:
        pass
    try:
        store.mutate({'revision': res2['data']['revision'], 'action': 'photo-add', 'id': item_before['id'], 'photo': {'type': 'image/png', 'data': jpeg_b64}})
        raise AssertionError('mismatched image header accepted')
    except ValueError:
        pass

    pid1 = item_after['photos'][0]['id']
    pid2 = item_after['photos'][1]['id']
    raw_bytes, raw_mime = store.photo_bytes(pid1)
    assert raw_bytes == jpeg_bytes and raw_mime == 'image/jpeg'
    try:
        store.photo_bytes('../evil')
        raise AssertionError('path traversal photo id accepted')
    except ValueError:
        pass

    # Backup includes photoFiles; removing photos & importing backup restores them and cleans orphans
    backup = store.backup()
    assert set(backup['photoFiles'].keys()) == {pid1, pid2}
    res3, st3 = store.mutate({'revision': res2['data']['revision'], 'action': 'photo-remove', 'id': item_before['id'], 'photoId': pid1})
    assert st3 == 200
    assert not (Path(store.photo_dir) / f'{pid1}.jpg').exists()

    orphan = Path(store.photo_dir) / '00000000000000000000000000000000.jpg'
    orphan.write_bytes(jpeg_bytes)
    res4, st4 = store.mutate({'revision': res3['data']['revision'], 'action': 'import', 'backup': backup})
    assert st4 == 200
    assert (Path(store.photo_dir) / f'{pid1}.jpg').read_bytes() == jpeg_bytes
    assert (Path(store.photo_dir) / f'{pid2}.jpg').read_bytes() == jpeg_bytes
    assert not orphan.exists()
print('PASS metal photos: max 2, header check, path safety, unchanged updatedAt/history, delete cleanup and backup restore')
