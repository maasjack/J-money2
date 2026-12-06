"""Per-item precious metals, on-open quotes and dated valuations on NAS."""
import base64
import copy
import json
import os
import re
import threading
import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from urllib.request import Request, urlopen

BEIJING = timezone(timedelta(hours=8))
TROY_GRAMS = Decimal('31.1034768')
MATERIALS = {'Au999': ('XAU', Decimal('.999')), 'Au750': ('XAU', Decimal('.750')), 'Pt950': ('XPT', Decimal('.950'))}
STATES = ('held', 'sold', 'transferred')
PHOTO_TYPES = {'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp'}
MAX_PHOTOS = 2
MAX_PHOTO_BYTES = 3 * 1024 * 1024
PHOTO_ID = re.compile(r'^[0-9a-f]{32}$')


def decode_photo(payload):
    if not isinstance(payload, dict):
        raise ValueError('照片格式不支持或已损坏')
    ptype = payload.get('type')
    data = payload.get('data')
    if ptype not in PHOTO_TYPES or not isinstance(data, str) or len(data) > MAX_PHOTO_BYTES * 4 // 3 + 16:
        raise ValueError('照片格式不支持或已损坏')
    try:
        raw = base64.b64decode(data, validate=True)
    except Exception as exc:
        raise ValueError('照片格式不支持或已损坏') from exc
    if not (1 <= len(raw) <= MAX_PHOTO_BYTES):
        raise ValueError('照片格式不支持或已损坏')
    if ptype == 'image/jpeg' and not raw.startswith(b'\xff\xd8\xff'):
        raise ValueError('照片格式不支持或已损坏')
    if ptype == 'image/png' and not raw.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('照片格式不支持或已损坏')
    if ptype == 'image/webp' and not (len(raw) >= 12 and raw[:4] == b'RIFF' and raw[8:12] == b'WEBP'):
        raise ValueError('照片格式不支持或已损坏')
    return raw, ptype


def photo_entries(item):
    return item.get('photos') or []


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def today():
    return datetime.now(BEIJING).date().isoformat()


def atomic_write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temporary = path + '.tmp'
    with open(temporary, 'w', encoding='utf-8') as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def number(value, label, places=None, positive=False):
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(label + '格式错误')
    if not result.is_finite() or result < 0 or (positive and result == 0) or result > Decimal('1000000000000'):
        raise ValueError(label + '超出有效范围')
    if places is not None and result != result.quantize(Decimal(10) ** -places):
        raise ValueError(label + '最多支持' + str(places) + '位小数')
    return result


def item_fields(payload):
    if not isinstance(payload, dict):
        raise ValueError('物品格式错误')
    result = {}
    for key, limit in [('name', 120), ('holder', 120), ('note', 2000), ('purchaseDate', 10)]:
        value = payload.get(key, '')
        if not isinstance(value, str) or len(value) > limit:
            raise ValueError('物品字段格式错误')
        result[key] = value.strip()
    if not result['name']:
        raise ValueError('请填写物品名称')
    if result['purchaseDate']:
        datetime.strptime(result['purchaseDate'], '%Y-%m-%d')
    material = payload.get('material')
    if material not in MATERIALS:
        raise ValueError('请选择 Au999、Au750 或 Pt950')
    result['material'] = material
    result['weight'] = str(number(payload.get('weight'), '金属净重', 3, True))
    cost = payload.get('cost')
    result['cost'] = None if cost in (None, '') else str(number(cost, '购入总价', 2))
    return result


def validate_quote(symbol, payload):
    if not isinstance(payload, dict) or payload.get('symbol') != symbol or payload.get('currency') != 'CNY':
        raise ValueError('行情币种或材质错误')
    price = number(payload.get('price'), '行情价格', positive=True)
    asof = payload.get('updatedAt', '')
    observed = datetime.fromisoformat(asof.replace('Z', '+00:00'))
    if observed.tzinfo is None or observed > datetime.now(timezone.utc) + timedelta(minutes=5):
        raise ValueError('行情时间错误')
    return {'symbol': symbol, 'currency': 'CNY', 'price': str(price),
            'gram': str(price / TROY_GRAMS), 'updatedAt': asof,
            'fetchedAt': timestamp(), 'source': 'gold-api.com', 'error': ''}


def valuation(item, quotes):
    symbol, purity = MATERIALS[item['material']]
    quote = quotes.get(symbol)
    if not quote or not quote.get('price'):
        return None
    value = Decimal(item['weight']) * purity * Decimal(quote['price']) / TROY_GRAMS
    return int((value * 100).quantize(Decimal('1'), rounding=ROUND_HALF_UP))


def calendar_date(value):
    moment = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(BEIJING).date().isoformat()


def holding_at(item, date):
    """Reconstruct holdings, while purchase-date corrections apply retroactively."""
    acquired = item['purchaseDate'] or calendar_date(item['createdAt'])
    if item['deleted'] or date < acquired:
        return None
    events = sorted(item['events'], key=lambda event: calendar_date(event['at']))
    status_events = [event for event in events if event['action'] in STATES]
    status = 'held'
    for event in status_events:
        if calendar_date(event['at']) <= date:
            status = event['action']
    # Backups may contain a final status without a separate transition event.
    if not status_events and calendar_date(item['updatedAt']) <= date:
        status = item['status']
    if status != 'held':
        return None
    fields = dict(item)
    for event in reversed(events):
        if event['action'] == 'edit' and calendar_date(event['at']) > date:
            fields['weight'] = event['before']['weight']
            fields['material'] = event['before']['material']
    return fields


def reference_history(state):
    """Value each holding transition with the same currently available quotes."""
    dates = set()
    items = [item for item in state['items'] if not item['deleted']]
    for item in items:
        dates.add(item['purchaseDate'] or calendar_date(item['createdAt']))
        dates.add(calendar_date(item['updatedAt']))
        for event in item['events']:
            if event['action'] in STATES or event['action'] == 'edit':
                dates.add(calendar_date(event['at']))
    history = []
    for date in sorted(dates):
        cents, missing = 0, 0
        for item in items:
            fields = holding_at(item, date)
            if fields is None:
                continue
            value = valuation(fields, state['quotes'])
            if value is None:
                missing += 1
            else:
                cents += value
        history.append({'date': date, 'cents': cents, 'missing': missing})
    return history


class MetalStore:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, 'metals', 'metals.json')
        self.photo_dir = os.path.join(data_dir, 'metals', 'photos')
        self.journal = os.path.join(data_dir, 'metals', 'member-save.json')
        self.ledger = os.path.join(data_dir, 'data.csv')
        self.lock = threading.RLock()
        self.refreshing = False
        self.refresh_error = ''
        self.last_attempt = None
        self.generation = 0
        self.recover_members()

    def load(self):
        self.recover_members()
        try:
            with open(self.path, encoding='utf-8') as stream:
                state = json.load(stream)
        except FileNotFoundError:
            return {'version': 1, 'revision': 0, 'items': [], 'quotes': {}, 'snapshots': [], 'trackingStart': None}
        if state.get('version') != 1 or not isinstance(state.get('items'), list):
            raise ValueError('贵金属数据格式异常，请从备份恢复')
        return state

    def write(self, state):
        atomic_write(self.path, json.dumps(state, ensure_ascii=False, allow_nan=False))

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

    def photo_bytes(self, pid):
        if not isinstance(pid, str) or not PHOTO_ID.match(pid):
            raise ValueError('照片编号错误')
        with self.lock:
            state = self.load()
            for item in state['items']:
                for entry in photo_entries(item):
                    if entry.get('id') == pid:
                        path = self._photo_path(pid, entry['type'])
                        with open(path, 'rb') as stream:
                            return stream.read(), entry['type']
            raise FileNotFoundError(pid)

    def backup(self):
        with self.lock:
            state = self.load()
            files = {}
            for item in state['items']:
                for entry in photo_entries(item):
                    pid = entry.get('id')
                    ptype = entry.get('type')
                    try:
                        path = self._photo_path(pid, ptype)
                        with open(path, 'rb') as stream:
                            files[pid] = base64.b64encode(stream.read()).decode('ascii')
                    except (FileNotFoundError, ValueError, OSError):
                        continue
            return {**state, 'photoFiles': files}

    def _cleanup_photos(self, state):
        keep = {entry['id'] for item in state['items'] for entry in photo_entries(item)}
        if not os.path.isdir(self.photo_dir):
            return
        for name in os.listdir(self.photo_dir):
            stem = os.path.splitext(name)[0]
            if stem not in keep:
                try:
                    os.unlink(os.path.join(self.photo_dir, name))
                except OSError:
                    pass

    def snapshot(self, state):
        if not state['trackingStart']:
            return
        entries = []
        for item in state['items']:
            fields = holding_at(item, today())
            if fields is None:
                continue
            symbol = MATERIALS[fields['material']][0]
            entries.append({'id': item['id'], 'holder': item['holder'], 'material': fields['material'],
                            'weight': fields['weight'], 'valueCents': valuation(fields, state['quotes']),
                            'quoteAt': state['quotes'].get(symbol, {}).get('updatedAt')})
        snap = {'date': today(), 'items': entries}
        state['snapshots'] = [s for s in state['snapshots'] if s['date'] != snap['date']] + [snap]
        state['snapshots'].sort(key=lambda s: s['date'])

    def response(self):
        with self.lock:
            state = self.load()
            before = copy.deepcopy(state['snapshots'])
            self.snapshot(state)
            if before != state['snapshots']:
                self.write(state)
            return {'ok': True, 'data': state, 'history': reference_history(state),
                    'refreshing': self.refreshing, 'refreshError': self.refresh_error}

    def mutate(self, request):
        with self.lock:
            state = self.load()
            if request.get('revision') != state['revision']:
                return {'ok': False, 'error': '贵金属已被其他页面修改，请重新读取后提交'}, 409
            action = request.get('action')
            unlink_after_write = None
            cleanup_after_write = False
            if action == 'import':
                raw_backup = request.get('backup')
                if not isinstance(raw_backup, dict):
                    raise ValueError('请选择有效的贵金属 JSON 备份')
                backup = dict(raw_backup)
                files = backup.pop('photoFiles', None)
                if files is None:
                    files = {}
                if not isinstance(files, dict):
                    raise ValueError('备份照片格式错误')
                state = self.validate_backup(backup)
                state['revision'] = self.load()['revision']
                for item in state['items']:
                    for entry in photo_entries(item):
                        pid = entry['id']
                        if pid in files:
                            content, ptype = decode_photo({'type': entry['type'], 'data': files[pid]})
                            if ptype != entry['type']:
                                raise ValueError('照片格式与备份不一致')
                            self._write_photo(pid, ptype, content)
                cleanup_after_write = True
                self.generation += 1
            elif action == 'upsert':
                fields = item_fields(request.get('item'))
                item_id = request['item'].get('id')
                if item_id:
                    item = self.find(state, item_id)
                    if item['deleted']:
                        raise ValueError('物品已删除，请先恢复再编辑')
                    item['events'].append({'at': timestamp(), 'action': 'edit', 'before': item_fields(item)})
                    item.update(fields)
                else:
                    item = dict(fields, id=uuid.uuid4().hex, status='held', deleted=False,
                                createdAt=timestamp(), events=[])
                    state['items'].append(item)
                    state['trackingStart'] = state['trackingStart'] or today()
                item['updatedAt'] = timestamp()
            elif action == 'photo-add':
                item = self.find(state, request.get('id'))
                if item['deleted']:
                    raise ValueError('物品已删除，请先恢复')
                photos = item.setdefault('photos', [])
                if len(photos) >= MAX_PHOTOS:
                    raise ValueError('每件物品最多 2 张照片')
                content, ptype = decode_photo(request.get('photo'))
                pid = uuid.uuid4().hex
                self._write_photo(pid, ptype, content)
                photos.append({'id': pid, 'type': ptype, 'size': len(content), 'addedAt': timestamp()})
            elif action == 'photo-remove':
                item = self.find(state, request.get('id'))
                pid = request.get('photoId')
                photos = item.get('photos') or []
                target = next((p for p in photos if p.get('id') == pid), None)
                if target is None:
                    raise ValueError('照片已不存在')
                item['photos'] = [p for p in photos if p.get('id') != pid]
                unlink_after_write = self._photo_path(pid, target['type'])
            else:
                item = self.find(state, request.get('id'))
                if action == 'status':
                    if item['deleted']:
                        raise ValueError('物品已删除，请先恢复')
                    status = request.get('status')
                    if status not in STATES:
                        raise ValueError('持有状态错误')
                    proceeds = request.get('proceeds')
                    proceeds = None if proceeds in (None, '') else str(number(proceeds, '成交金额', 2))
                    item['events'].append({'at': timestamp(), 'action': status, 'proceeds': proceeds})
                    item['status'] = status
                elif action in ('delete', 'restore'):
                    item['deleted'] = action == 'delete'
                    item['events'].append({'at': timestamp(), 'action': action})
                else:
                    raise ValueError('未知贵金属操作')
                item['updatedAt'] = timestamp()
            state['revision'] += 1
            self.snapshot(state)
            self.write(state)
            if unlink_after_write:
                try:
                    os.unlink(unlink_after_write)
                except FileNotFoundError:
                    pass
            if cleanup_after_write:
                self._cleanup_photos(state)
            return self.response(), 200

    @staticmethod
    def find(state, item_id):
        for item in state['items']:
            if item['id'] == item_id:
                return item
        raise ValueError('物品已不存在，请重新读取')

    def validate_backup(self, backup):
        if not isinstance(backup, dict) or backup.get('version') != 1:
            raise ValueError('请选择有效的贵金属 JSON 备份')
        result = copy.deepcopy(backup)
        if not isinstance(result.get('items'), list) or not isinstance(result.get('snapshots'), list) or not isinstance(result.get('quotes'), dict):
            raise ValueError('备份缺少明细、行情或快照')
        ids = set()
        photo_ids = set()
        for item in result['items']:
            fields = item_fields(item)
            item_id = item.get('id')
            if not isinstance(item_id, str) or not item_id or item_id in ids or len(item_id) > 100:
                raise ValueError('物品编号缺失或重复')
            ids.add(item_id)
            if item.get('status') not in STATES or type(item.get('deleted')) is not bool or not isinstance(item.get('events'), list):
                raise ValueError('物品状态或记录错误')
            for field in ('createdAt', 'updatedAt'):
                datetime.fromisoformat(item[field].replace('Z', '+00:00'))
            for event in item['events']:
                if not isinstance(event, dict) or event.get('action') not in (*STATES, 'edit', 'delete', 'restore'):
                    raise ValueError('物品变更记录格式错误')
                calendar_date(event['at'])
                if event['action'] == 'edit':
                    event['before'] = item_fields(event['before'])
            photos = item.get('photos', [])
            if not isinstance(photos, list) or len(photos) > MAX_PHOTOS:
                raise ValueError('物品照片数量或格式错误')
            normalized_photos = []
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
                normalized_photos.append({
                    'id': pid,
                    'type': ptype,
                    'size': size_int,
                    'addedAt': str(entry.get('addedAt') or ''),
                })
            item.update(fields)
            if 'photos' in item or normalized_photos:
                item['photos'] = normalized_photos
        dates = set()
        for snap in result['snapshots']:
            date = snap['date']
            datetime.strptime(date, '%Y-%m-%d')
            if date > today() or date in dates:
                raise ValueError('快照日期重复或超出今天')
            dates.add(date)
            item_ids = set()
            for entry in snap['items']:
                if entry['id'] not in ids or entry['id'] in item_ids or entry['material'] not in MATERIALS:
                    raise ValueError('快照物品关联错误')
                item_ids.add(entry['id'])
                number(entry['weight'], '快照重量', 3, True)
                if not isinstance(entry.get('holder'), str):
                    raise ValueError('快照持有人错误')
                if entry.get('valueCents') is not None:
                    number(entry['valueCents'], '快照金额', 0)
                if entry.get('quoteAt'):
                    datetime.fromisoformat(entry['quoteAt'].replace('Z', '+00:00'))
        for symbol, quote in result['quotes'].items():
            if symbol not in ('XAU', 'XPT'):
                raise ValueError('行情材质错误')
            if quote.get('price'):
                validated = validate_quote(symbol, quote)
                # Preserve the time this quote was actually received.
                validated['fetchedAt'] = quote.get('fetchedAt', quote['updatedAt'])
                validated['error'] = str(quote.get('error', ''))
                result['quotes'][symbol] = validated
        start = result.get('trackingStart')
        if result['items'] and not start:
            raise ValueError('备份缺少统计起始日期')
        if start:
            datetime.strptime(start, '%Y-%m-%d')
            if start > today() or any(day < start for day in dates):
                raise ValueError('统计起始日期错误')
        return result

    def refresh(self):
        with self.lock:
            self.load()  # A corrupt store must never be replaced with an empty cache.
            now = datetime.now(timezone.utc)
            if self.refreshing or (self.last_attempt and (now - self.last_attempt).total_seconds() < 30):
                return self.response()
            self.last_attempt = now
            self.refreshing = True
            self.refresh_error = ''
            threading.Thread(target=self.fetch_quotes, args=(self.generation,), daemon=True).start()
            return self.response()

    def fetch_quotes(self, generation):
        quotes = {}
        for symbol in ('XAU', 'XPT'):
            try:
                request = Request('https://api.gold-api.com/price/' + symbol + '/CNY', headers={'User-Agent': 'Goldnest/4.1.1'})
                with urlopen(request, timeout=5) as response:
                    quotes[symbol] = validate_quote(symbol, json.load(response))
            except Exception:
                quotes[symbol] = {'error': '行情获取失败，请稍后手动刷新', 'attemptedAt': timestamp()}
        with self.lock:
            try:
                if generation != self.generation:
                    return
                state = self.load()
                for symbol, quote in quotes.items():
                    state['quotes'][symbol] = {**state['quotes'].get(symbol, {}), **quote}
                self.snapshot(state)
                self.write(state)
            except Exception:
                self.refresh_error = '行情保存失败，请检查 NAS 数据目录后重新读取'
            finally:
                self.refreshing = False

    @staticmethod
    def member_names(csv):
        marker = '\n#MEMBERS\n'
        if marker not in csv:
            return set()
        members = json.loads(csv.split(marker, 1)[1].splitlines()[0])
        return {member['name'] for member in members}

    def save_ledger(self, previous, content, rename=None):
        """Journal member changes together with the ledger for crash recovery."""
        with self.lock:
            old_names, new_names = self.member_names(previous), self.member_names(content)
            removed = old_names - new_names
            if not removed or not os.path.exists(self.path):
                atomic_write(self.ledger, content)
                return False
            mapping = {name: '' for name in removed}
            if rename:
                if rename.get('from') not in removed or rename.get('to') not in new_names:
                    raise ValueError('成员改名与账本不一致')
                mapping[rename['from']] = rename['to']
            state = self.load()
            changed = False
            for item in state['items']:
                if item['holder'] in mapping:
                    item['holder'] = mapping[item['holder']]
                    item['updatedAt'] = timestamp()
                    changed = True
            if not changed:
                atomic_write(self.ledger, content)
                return False
            state['revision'] += 1
            self.snapshot(state)
            atomic_write(self.journal, json.dumps({'ledger': content, 'metals': state}, ensure_ascii=False))
            self.recover_members()
            return True

    def recover_members(self):
        with self.lock:
            if os.path.exists(self.journal):
                with open(self.journal, encoding='utf-8') as stream:
                    pending = json.load(stream)
                self.write(pending['metals'])
                atomic_write(self.ledger, pending['ledger'])
                os.unlink(self.journal)
