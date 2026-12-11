"""Nonblocking Windows alarm bursts, stopped immediately when inactive."""
import sys
try:
    import winsound
except ImportError:
    winsound = None

class Alarm:
    def __init__(self, enabled=True, interval=3., duration=2., sound='SystemExclamation'):
        self.enabled, self.interval, self.duration, self.sound = enabled, interval, duration, sound
        self.until = self.next_play = None
        self.count = 0

    def update(self, active, now):
        if not active or not self.enabled:
            self.close()
            self.next_play = None
            return
        if self.until is not None:
            if now < self.until:
                return
            self.close()
            self.next_play = now + self.interval
        if self.next_play is not None and now < self.next_play:
            return
        if winsound is not None:
            try:
                winsound.PlaySound(self.sound, winsound.SND_ALIAS | winsound.SND_ASYNC | winsound.SND_LOOP)
            except RuntimeError:
                return
        else:
            sys.stdout.write('\a')
            sys.stdout.flush()
        self.count += 1
        self.until = now + self.duration

    def close(self):
        if self.until is not None and winsound is not None:
            winsound.PlaySound(None, 0)
        self.until = None
