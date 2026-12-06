"""Per-device photo storage, validation, cleanup, and backup on NAS."""
import base64
import copy
import json
import os
import uuid
from metals import MAX_PHOTOS, PHOTO_ID, PHOTO_TYPES, atomic_write, decode_photo, timestamp


class DeviceStore:
    def __init__(self, data_dir):
        self.dir = os.path.join(data_dir, 'devices')
        self.path = os.path.join(self.dir, 'devices.json')
        self.photo_dir = os.path.join(self.dir, 'photos')

    def _photo_path(self, pid, ptype):
        if not isinstance(pid, str) or not PHOTO_ID.match(pid) or ptype not in PHOTO_TYPES:
            raise ValueError('照片编号或格式错误')
        return os.path.join(self.photo_dir, f'{pid}.{PHOTO_TYPES[ptype]}')

    def _write_photo(self, pid, ptype, content):
        path = self._photo_path(pid, ptype)
        os.makedirs(self.photo_dir, exist_ok=True)
        temporary = path + '.tmp'
        with open(temporary, 'wb') as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)

    @staticmethod
    def _photo_entries(device):
        return device.get('photos') or []

    def _cleanup_photos(self, state):
        keep = {entry['id'] for dev in state.get('devices', []) for entry in self._photo_entries(dev)}
        if not os.path.isdir(self.photo_dir):
            return
        for name in os.listdir(self.photo_dir):
            stem = os.path.splitext(name)[0]
            if stem not in keep:
                try:
                    os.unlink(os.path.join(self.photo_dir, name))
                except OSError:
                    pass

    def load(self):
        if not os.path.exists(self.path):
            return None
        with open(self.path, 'r', encoding='utf-8') as stream:
            return json.load(stream)

    def _write_state(self, state):
        atomic_write(self.path, json.dumps(state, ensure_ascii=False, indent=1))

    def save(self, payload):
        if not isinstance(payload, dict) or not isinstance(payload.get('devices'), list):
            raise ValueError('数据结构不符')
        state = dict(payload)
        state.pop('photoFiles', None)
        self._write_state(state)
        self._cleanup_photos(state)

    @staticmethod
    def find_device(state, device_id):
        for dev in state.get('devices', []):
            if dev.get('id') == device_id:
                return dev
        raise ValueError('设备不存在，请刷新后重试')

    def add_photo(self, device_id, photo_payload):
        state = self.load()
        if state is None:
            raise ValueError('设备库为空，请先保存设备')
        device = self.find_device(state, device_id)
        photos = device.setdefault('photos', [])
        if len(photos) >= MAX_PHOTOS:
            raise ValueError('每台设备最多 2 张照片')
        content, ptype = decode_photo(photo_payload)
        pid = uuid.uuid4().hex
        self._write_photo(pid, ptype, content)
        photos.append({'id': pid, 'type': ptype, 'size': len(content), 'addedAt': timestamp()})
        self._write_state(state)
        return state

    def remove_photo(self, device_id, photo_id):
        state = self.load()
        if state is None:
            raise ValueError('设备库为空')
        device = self.find_device(state, device_id)
        photos = self._photo_entries(device)
        target = next((p for p in photos if p.get('id') == photo_id), None)
        if target is None:
            raise ValueError('照片已不存在')
        device['photos'] = [p for p in photos if p.get('id') != photo_id]
        self._write_state(state)
        try:
            os.unlink(self._photo_path(photo_id, target['type']))
        except FileNotFoundError:
            pass
        return state

    def photo_bytes(self, pid):
        if not isinstance(pid, str) or not PHOTO_ID.match(pid):
            raise ValueError('照片编号错误')
        state = self.load()
        if state is None:
            raise FileNotFoundError(pid)
        for dev in state.get('devices', []):
            for entry in self._photo_entries(dev):
                if entry.get('id') == pid:
                    path = self._photo_path(pid, entry['type'])
                    with open(path, 'rb') as stream:
                        return stream.read(), entry['type']
        raise FileNotFoundError(pid)

    def backup(self):
        state = self.load() or {'devices': [], 'locations': [], 'types': []}
        files = {}
        for dev in state.get('devices', []):
            for entry in self._photo_entries(dev):
                pid = entry.get('id')
                ptype = entry.get('type')
                try:
                    path = self._photo_path(pid, ptype)
                    with open(path, 'rb') as stream:
                        files[pid] = base64.b64encode(stream.read()).decode('ascii')
                except (FileNotFoundError, ValueError, OSError):
                    continue
        return {**state, 'photoFiles': files}

    def import_backup(self, raw_backup):
        if not isinstance(raw_backup, dict) or not isinstance(raw_backup.get('devices'), list):
            raise ValueError('不是设备库备份文件')
        backup = copy.deepcopy(raw_backup)
        files = backup.pop('photoFiles', None)
        if files is None:
            files = {}
        if not isinstance(files, dict):
            raise ValueError('备份照片格式错误')
        photo_ids = set()
        decoded = []
        for dev in backup['devices']:
            if not isinstance(dev, dict):
                raise ValueError('设备数据格式错误')
            if 'photos' not in dev or dev['photos'] is None:
                continue
            photos = dev['photos']
            if not isinstance(photos, list) or len(photos) > MAX_PHOTOS:
                raise ValueError('设备照片数量或格式错误')
            normalized = []
            for entry in photos:
                if not isinstance(entry, dict):
                    raise ValueError('照片记录格式错误')
                pid = entry.get('id')
                ptype = entry.get('type')
                if not isinstance(pid, str) or not PHOTO_ID.match(pid) or pid in photo_ids or ptype not in PHOTO_TYPES:
                    raise ValueError('照片编号或格式错误')
                photo_ids.add(pid)
                try:
                    size_int = int(entry.get('size') or 0)
                except (ValueError, TypeError) as exc:
                    raise ValueError('照片大小错误') from exc
                if size_int < 0:
                    raise ValueError('照片大小错误')
                normalized.append({
                    'id': pid,
                    'type': ptype,
                    'size': size_int,
                    'addedAt': str(entry.get('addedAt') or ''),
                })
                if pid in files:
                    content, actual_type = decode_photo({'type': ptype, 'data': files[pid]})
                    if actual_type != ptype:
                        raise ValueError('照片格式与备份不一致')
                    decoded.append((pid, ptype, content))
            dev['photos'] = normalized
        for pid, ptype, content in decoded:
            self._write_photo(pid, ptype, content)
        self._write_state(backup)
        self._cleanup_photos(backup)
        return backup
