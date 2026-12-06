"""Run with python3 tests/devices-persistence.py. Only temporary NAS stores are used."""
import base64
import importlib.util
from pathlib import Path
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'goldnest/app/server'))
spec = importlib.util.spec_from_file_location('devices', root / 'goldnest/app/server/devices.py')
devices = importlib.util.module_from_spec(spec)
spec.loader.exec_module(devices)

jpeg_bytes = b'\xff\xd8\xff\xe0' + b'\x00' * 64 + b'\xff\xd9'
jpeg_b64 = base64.b64encode(jpeg_bytes).decode('ascii')

with tempfile.TemporaryDirectory() as directory:
    store = devices.DeviceStore(directory)
    assert store.load() is None
    store.save({'devices': [{'id': 'dev1', 'name': '路由器', 'manuals': [], 'events': []}], 'locations': ['家里'], 'types': ['网络']})

    # Add up to 2 photos; reject 3rd and mismatched magic bytes
    state1 = store.add_photo('dev1', {'type': 'image/jpeg', 'data': jpeg_b64})
    state2 = store.add_photo('dev1', {'type': 'image/jpeg', 'data': jpeg_b64})
    photos = state2['devices'][0]['photos']
    assert len(photos) == 2
    pid1, pid2 = photos[0]['id'], photos[1]['id']

    try:
        store.add_photo('dev1', {'type': 'image/jpeg', 'data': jpeg_b64})
        raise AssertionError('3rd photo accepted')
    except ValueError:
        pass
    try:
        store.add_photo('dev1', {'type': 'image/png', 'data': jpeg_b64})
        raise AssertionError('mismatched image header accepted')
    except ValueError:
        pass

    raw, mime = store.photo_bytes(pid1)
    assert raw == jpeg_bytes and mime == 'image/jpeg'
    try:
        store.photo_bytes('../evil')
        raise AssertionError('path traversal photo id accepted')
    except ValueError:
        pass
    print('PASS device photo add (max 2), header check, byte read and path safety')

    # Backup includes photoFiles; remove_photo deletes file; import_backup restores & cleans orphans
    backup = store.backup()
    assert set(backup['photoFiles'].keys()) == {pid1, pid2}
    store.remove_photo('dev1', pid1)
    assert not (Path(store.photo_dir) / f'{pid1}.jpg').exists()

    orphan = Path(store.photo_dir) / '00000000000000000000000000000000.jpg'
    orphan.write_bytes(jpeg_bytes)
    restored = store.import_backup(backup)
    assert len(restored['devices'][0]['photos']) == 2
    assert (Path(store.photo_dir) / f'{pid1}.jpg').read_bytes() == jpeg_bytes
    assert (Path(store.photo_dir) / f'{pid2}.jpg').read_bytes() == jpeg_bytes
    assert not orphan.exists()

    # Deleting device via save() cleans up its photo files
    store.save({'devices': [], 'locations': ['家里'], 'types': ['网络']})
    assert not (Path(store.photo_dir) / f'{pid1}.jpg').exists()
    assert not (Path(store.photo_dir) / f'{pid2}.jpg').exists()
    print('PASS device photo remove, backup/import restore and orphan cleanup on device deletion')
