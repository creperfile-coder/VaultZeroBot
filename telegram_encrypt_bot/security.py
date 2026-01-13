from datetime import datetime, timedelta
from config import MAX_ATTEMPTS, BLOCK_MINUTES

_attempts = {}  # uid: [count, block_until]


def get_attempts(uid):
    return _attempts.get(uid)


def fail_attempt(uid):
    now = datetime.now()

    if uid not in _attempts:
        _attempts[uid] = [1, None]
    else:
        _attempts[uid][0] += 1

    if _attempts[uid][0] >= MAX_ATTEMPTS:
        _attempts[uid][1] = now + timedelta(minutes=BLOCK_MINUTES)


def check_block(uid):
    if uid not in _attempts:
        return False

    block_until = _attempts[uid][1]
    if block_until and datetime.now() < block_until:
        return True

    return False


def clear_attempts(uid):
    _attempts.pop(uid, None)
