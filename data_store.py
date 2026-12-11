"""Validated settings and transactional local daily history; no video is stored."""
import json
import math
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DEFAULTS = dict(camera=0, distance_ratio=1.2, posture_degrees=12., offset_threshold=.15,
                distance_delay=2., posture_delay=2., duration=2., interval=3.,
                break_minutes=30., break_reset=60., snooze_minutes=5.,
                calibration_seconds=3., sound=True, sound_name='SystemExclamation')
SOUNDS = ('SystemExclamation', 'SystemAsterisk', 'SystemHand')
METRICS = ('present', 'good', 'bad', 'close_time', 'distance_alerts', 'posture_alerts', 'alarms', 'breaks')

def validate(values):
    result = {}
    for key, default in DEFAULTS.items():
        value = values.get(key, default)
        if key == 'sound':
            if not isinstance(value, bool):
                raise ValueError('Sound must be on or off')
        elif key == 'sound_name':
            if value not in SOUNDS:
                raise ValueError('Choose a supported alarm sound')
        else:
            value = float(value)
            if not math.isfinite(value):
                raise ValueError(f'{key}: enter a finite number')
            if key == 'camera':
                if value < 0 or not value.is_integer():
                    raise ValueError('Camera must be a non-negative integer')
                value = int(value)
            elif key == 'distance_ratio':
                if not 1 < value <= 5:
                    raise ValueError('Distance ratio must be > 1 and <= 5')
            elif key in ('distance_delay', 'posture_delay', 'interval'):
                if not 0 <= value <= 3600:
                    raise ValueError(f'{key}: enter 0-3600 seconds')
            elif value <= 0 or value > 10000:
                raise ValueError(f'{key}: enter a positive value <= 10000')
        result[key] = value
    return result

class Store:
    def __init__(self, directory=None):
        self.directory = Path(directory) if directory else Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'DeskSenseMonitor'
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / 'settings.json'
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS daily (day TEXT PRIMARY KEY, ' +
                       ', '.join(f'{key} REAL NOT NULL DEFAULT 0' for key in METRICS) + ')')

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.directory / 'history.sqlite3', timeout=5)
        try:
            with db:
                yield db
        finally:
            db.close()

    def load(self):
        try:
            return validate(json.loads(self.path.read_text(encoding='utf-8'))), None
        except FileNotFoundError:
            return DEFAULTS.copy(), None
        except (ValueError, TypeError, AttributeError, OSError) as exc:
            return DEFAULTS.copy(), f'Settings reset to defaults: {exc}'

    def save(self, values):
        settings = validate(values)
        temp = self.path.with_suffix('.tmp')
        temp.write_text(json.dumps(settings, indent=2), encoding='utf-8')
        temp.replace(self.path)
        return settings

    def add(self, day, changes):
        with self.connect() as db:
            db.execute('INSERT OR IGNORE INTO daily(day) VALUES (?)', (day,))
            db.execute('UPDATE daily SET ' + ', '.join(f'{key}={key}+?' for key in METRICS) + ' WHERE day=?',
                       [changes.get(key, 0) for key in METRICS] + [day])

    def history(self):
        with self.connect() as db:
            return db.execute('SELECT day, ' + ', '.join(METRICS) + ' FROM daily ORDER BY day DESC').fetchall()

class BreakTimer:
    def __init__(self, minutes, reset_seconds):
        self.limit, self.reset = minutes * 60, reset_seconds
        self.elapsed = self.away = 0.

    def update(self, seconds, present):
        if present:
            self.away = 0
            self.elapsed += seconds
            if self.elapsed >= self.limit:
                self.elapsed = 0
                return True
        else:
            self.away += seconds
            if self.away >= self.reset:
                self.elapsed = 0
        return False
