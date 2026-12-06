"""Four-digit PIN authentication, network-scoped device trust, and brute-force lockout."""
import hashlib
import hmac
import ipaddress
import json
import math
import os
import re
import secrets
import time

PIN_RE = re.compile(r'^\d{4}$')
ITERATIONS = 120000
MAX_FAILS = 5
BASE_LOCK = 60
MAX_LOCK = 900
IDLE_SECONDS = 30 * 86400
MAX_DEVICES = 30
TOUCH_SECONDS = 3600


def atomic_write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temporary = path + '.tmp'
    with open(temporary, 'w', encoding='utf-8') as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def network_key(ip: str) -> str:
    if not isinstance(ip, str) or not ip.strip():
        return 'unknown'
    try:
        addr = ipaddress.ip_address(ip.strip())
    except ValueError:
        return 'unknown'
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped
    prefix = 24 if addr.version == 4 else 64
    return str(ipaddress.ip_network(f'{addr}/{prefix}', strict=False))


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def _hash_pin(pin: str, salt_hex: str, iterations: int = ITERATIONS) -> str:
    digest = hashlib.pbkdf2_hmac('sha256', pin.encode('utf-8'), bytes.fromhex(salt_hex), iterations)
    return digest.hex()


class AuthStore:
    def __init__(self, data_dir, clock=time.time):
        self.path = os.path.join(data_dir, 'security.json')
        self.clock = clock

    def load(self):
        try:
            with open(self.path, encoding='utf-8') as stream:
                state = json.load(stream)
        except FileNotFoundError:
            return {'version': 1, 'pin': None, 'failures': 0, 'lockedUntil': 0, 'devices': []}
        except (ValueError, OSError) as exc:
            raise ValueError('安全设置文件损坏，请停止应用后删除数据目录中的 security.json 重新设置 PIN') from exc
        if not isinstance(state, dict) or state.get('version') != 1 or not isinstance(state.get('devices'), list):
            raise ValueError('安全设置文件损坏，请停止应用后删除数据目录中的 security.json 重新设置 PIN')
        return state

    def save(self, state):
        atomic_write(self.path, json.dumps(state, ensure_ascii=False))

    def _prune(self, state, now):
        before = len(state['devices'])
        state['devices'] = [d for d in state['devices'] if now - float(d.get('lastUsedAt', 0)) <= IDLE_SECONDS]
        return len(state['devices']) != before

    def pin_set(self) -> bool:
        return self.load().get('pin') is not None

    def _find_device(self, state, token, network):
        if not token or not isinstance(token, str):
            return None
        target = _token_hash(token)
        for device in state['devices']:
            stored = device.get('tokenHash', '')
            if hmac.compare_digest(stored, target) and device.get('network') == network:
                return device
        return None

    def authorize(self, token, network) -> bool:
        state = self.load()
        if not state.get('pin'):
            return False
        now = self.clock()
        pruned = self._prune(state, now)
        device = self._find_device(state, token, network)
        if device is None:
            if pruned:
                self.save(state)
            return False
        if now - float(device.get('lastUsedAt', 0)) > TOUCH_SECONDS:
            device['lastUsedAt'] = now
            self.save(state)
        elif pruned:
            self.save(state)
        return True

    def status(self, token, network):
        state = self.load()
        now = self.clock()
        pruned = self._prune(state, now)
        if pruned:
            self.save(state)
        pin_set = state.get('pin') is not None
        authorized = bool(pin_set and self._find_device(state, token, network) is not None)
        return {
            'ok': True,
            'pinSet': pin_set,
            'authorized': authorized,
            'lockedSeconds': self._locked(state, now),
            'deviceCount': len(state['devices']),
        }

    def _issue(self, state, network, label, old_token):
        now = self.clock()
        if old_token and isinstance(old_token, str):
            old_hash = _token_hash(old_token)
            state['devices'] = [d for d in state['devices'] if not hmac.compare_digest(d.get('tokenHash', ''), old_hash)]
        token = secrets.token_urlsafe(32)
        clean_label = str(label or '').strip()[:160]
        state['devices'].append({
            'tokenHash': _token_hash(token),
            'network': network,
            'label': clean_label,
            'createdAt': now,
            'lastUsedAt': now,
        })
        state['devices'].sort(key=lambda d: float(d.get('lastUsedAt', 0)))
        if len(state['devices']) > MAX_DEVICES:
            state['devices'] = state['devices'][-MAX_DEVICES:]
        return token

    def setup(self, pin, token, network, label=''):
        state = self.load()
        if state.get('pin') is not None:
            return {'ok': False, 'error': 'PIN 已设置，请直接输入 PIN'}, 409
        if not isinstance(pin, str) or not PIN_RE.match(pin):
            return {'ok': False, 'error': '请输入 4 位数字 PIN'}, 400
        salt = secrets.token_bytes(16).hex()
        state['pin'] = {'salt': salt, 'hash': _hash_pin(pin, salt, ITERATIONS), 'iterations': ITERATIONS}
        state['failures'] = 0
        state['lockedUntil'] = 0
        new_token = self._issue(state, network, label, token)
        self.save(state)
        return {'ok': True, 'token': new_token}, 200

    def _locked(self, state, now=None) -> int:
        if now is None:
            now = self.clock()
        rem = float(state.get('lockedUntil', 0)) - now
        return max(0, int(math.ceil(rem))) if rem > 0 else 0

    def _fail(self, state):
        now = self.clock()
        state['failures'] = int(state.get('failures', 0)) + 1
        if state['failures'] >= MAX_FAILS:
            duration = min(MAX_LOCK, BASE_LOCK * (2 ** (state['failures'] - MAX_FAILS)))
            state['lockedUntil'] = now + duration
        self.save(state)

    def _verify_pin_hash(self, state, pin: str) -> bool:
        if not isinstance(pin, str) or not PIN_RE.match(pin):
            return False
        info = state['pin']
        candidate = _hash_pin(pin, info['salt'], int(info.get('iterations', ITERATIONS)))
        return hmac.compare_digest(candidate, info['hash'])

    def verify(self, pin, token, network, label=''):
        state = self.load()
        if state.get('pin') is None:
            return {'ok': False, 'error': '尚未设置 PIN'}, 409
        now = self.clock()
        locked = self._locked(state, now)
        if locked > 0:
            return {'ok': False, 'error': f'尝试次数过多，请 {locked} 秒后再试', 'lockedSeconds': locked}, 429
        if not self._verify_pin_hash(state, pin):
            self._fail(state)
            locked = self._locked(state, now)
            if locked > 0:
                return {'ok': False, 'error': f'PIN 错误次数过多，已锁定 {locked} 秒', 'lockedSeconds': locked}, 429
            remaining = MAX_FAILS - state['failures']
            msg = f'PIN 不正确，还可尝试 {remaining} 次' if remaining > 0 else 'PIN 不正确'
            return {'ok': False, 'error': msg}, 403
        state['failures'] = 0
        state['lockedUntil'] = 0
        self._prune(state, now)
        new_token = self._issue(state, network, label, token)
        self.save(state)
        return {'ok': True, 'token': new_token}, 200

    def change(self, old_pin, new_pin, token, network, label=''):
        state = self.load()
        if not state.get('pin') or self._find_device(state, token, network) is None:
            return {'ok': False, 'error': '请先解锁后再修改 PIN'}, 401
        now = self.clock()
        locked = self._locked(state, now)
        if locked > 0:
            return {'ok': False, 'error': f'尝试次数过多，请 {locked} 秒后再试', 'lockedSeconds': locked}, 429
        if not self._verify_pin_hash(state, old_pin):
            self._fail(state)
            locked = self._locked(state, now)
            if locked > 0:
                return {'ok': False, 'error': f'PIN 错误次数过多，已锁定 {locked} 秒', 'lockedSeconds': locked}, 429
            remaining = MAX_FAILS - state['failures']
            msg = f'旧 PIN 不正确，还可尝试 {remaining} 次' if remaining > 0 else '旧 PIN 不正确'
            return {'ok': False, 'error': msg}, 403
        if not isinstance(new_pin, str) or not PIN_RE.match(new_pin):
            return {'ok': False, 'error': '请输入 4 位数字新 PIN'}, 400
        salt = secrets.token_bytes(16).hex()
        state['pin'] = {'salt': salt, 'hash': _hash_pin(new_pin, salt, ITERATIONS), 'iterations': ITERATIONS}
        state['failures'] = 0
        state['lockedUntil'] = 0
        state['devices'] = []
        new_token = self._issue(state, network, label, None)
        self.save(state)
        return {'ok': True, 'token': new_token}, 200

    def forget_others(self, token, network):
        state = self.load()
        if not state.get('pin'):
            return {'ok': False, 'error': '尚未设置 PIN'}, 401
        current = self._find_device(state, token, network)
        if current is None:
            return {'ok': False, 'error': '请先解锁后再操作'}, 401
        before = len(state['devices'])
        state['devices'] = [current]
        removed = max(0, before - 1)
        if removed:
            self.save(state)
        return {'ok': True, 'removed': removed}, 200
