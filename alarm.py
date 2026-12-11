"""Non-blocking Windows notification sound with rate limiting."""
import sys

try:
    import winsound
except ImportError:
    winsound = None


class Alarm:
    def __init__(self, enabled=True, interval=3.0):
        self.enabled = enabled
        self.interval = interval
        self.last_played = None

    def update(self, active, now):
        if not active:
            self.last_played = None
            return
        if not self.enabled:
            return
        if self.last_played is not None and now - self.last_played < self.interval:
            return
        self.last_played = now
        if winsound is not None:
            try:
                # Asynchronous playback keeps webcam capture responsive.
                winsound.PlaySound("SystemExclamation",
                                   winsound.SND_ALIAS | winsound.SND_ASYNC)
            except RuntimeError:
                print("\a", end="", flush=True)
        else:
            sys.stdout.write("\a")
            sys.stdout.flush()

    def close(self):
        if self.enabled and winsound is not None:
            winsound.PlaySound(None, 0)
