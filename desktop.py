"""Desk Sense desktop dashboard, local history and configurable reminders."""
import queue
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk
from branding import logo
from alarm import Alarm
from monitor import Monitor
from data_store import Store, DEFAULTS, SOUNDS, METRICS, BreakTimer, validate


def duration(seconds):
    seconds = int(seconds)
    return f'{seconds // 3600:02d}:{seconds // 60 % 60:02d}:{seconds % 60:02d}'


def snapshot(monitor, alarm, breaks):
    return dict(zip(METRICS, (monitor.present_seconds, monitor.good_seconds,
                monitor.bad_seconds, monitor.close_seconds, monitor.distance_alert_count,
                monitor.posture_alert_count, alarm.count, breaks)))


def persist_delta(store, previous, current, start, end):
    """Split accumulated time across local midnight; events belong to end date."""
    changes = {k: current[k] - previous[k] for k in METRICS}
    total = (end - start).total_seconds()
    cursor = start
    while cursor.date() < end.date() and total > 0:
        boundary = datetime.combine(cursor.date() + timedelta(days=1), datetime.min.time())
        fraction = (boundary - cursor).total_seconds() / total
        store.add(cursor.date().isoformat(), {k: changes[k] * fraction for k in METRICS[:4]})
        cursor = boundary
    fraction = max(0, (end - cursor).total_seconds() / total) if total > 0 else 1
    store.add(end.date().isoformat(), {k: changes[k] * fraction if k in METRICS[:4] else changes[k] for k in METRICS})


class DesktopApp:
    def __init__(self, root, store=None, enable_tray=True):
        self.root = root
        self.store = store or Store()
        self.settings, warning = self.store.load()
        self.commands = queue.Queue()
        self.events = queue.Queue()
        self.frames = queue.Queue(maxsize=1)
        self.stop = threading.Event()
        self.worker = None
        self.closing = False
        self.paused = False
        self.tray = None
        self.test_alarm = None
        self.save_job = None
        root.title('Desk Sense Monitor')
        self.app_icon = ImageTk.PhotoImage(logo(64))
        root.iconphoto(True, self.app_icon)
        root.geometry(f'{min(960, root.winfo_screenwidth() - 60)}x{min(720, root.winfo_screenheight() - 100)}')
        root.minsize(620, 500)
        self.status = tk.StringVar(value=warning or 'Ready. Start a session and calibrate while sitting upright.')
        self.stats = tk.StringVar(value='No session yet')
        self.notice = tk.StringVar(value='')
        self.snooze_status = tk.StringVar(value='Sound ready')
        self.vars = {k: (tk.BooleanVar(value=v) if isinstance(v, bool) else tk.StringVar(value=str(v))) for k, v in self.settings.items()}
        outer = ttk.Frame(root, padding=12)
        outer.pack(fill='both', expand=True)
        header = ttk.Frame(outer)
        header.pack(fill='x')
        self.header_logo = ImageTk.PhotoImage(logo(52))
        ttk.Label(header, image=self.header_logo).pack(side='left', padx=(0, 12))
        ttk.Label(header, text='Desk Sense Monitor', font=('Segoe UI', 22, 'bold')).pack(side='left')
        self.tabs = ttk.Notebook(outer)
        self.tabs.pack(fill='both', expand=True, pady=8)
        dashboard, settings, history, guide = [ttk.Frame(self.tabs, padding=10) for _ in range(4)]
        for frame, title in zip((dashboard, settings, history, guide), ('Dashboard', 'Settings', 'Daily history', 'Calibration guide')):
            self.tabs.add(frame, text=title)
        dashboard.columnconfigure(0, weight=1)
        dashboard.rowconfigure(2, weight=1)
        controls = ttk.Frame(dashboard)
        controls.grid(row=0, column=0, sticky='ew', pady=(0, 6))
        actions = [('Start', self.start), ('Stop', self.stop.set), ('Pause / Resume', self.toggle_pause),
                   ('Recalibrate', lambda: self.commands.put(('recalibrate', None))),
                   ('Snooze', self.snooze), ('Sound test', self.sound_test), ('Hide to tray', self.hide)]
        self.control_buttons = [ttk.Button(controls, text=label, command=action) for label, action in actions]
        def arrange_controls(event):
            columns = max(1, min(7, event.width // 135))
            for col in range(7):
                controls.columnconfigure(col, weight=1 if col < columns else 0)
            for index, button in enumerate(self.control_buttons):
                button.grid(row=index // columns, column=index % columns, sticky='ew', padx=3, pady=3)
        controls.bind('<Configure>', arrange_controls)
        self.dashboard_labels = []
        for row, variable in ((1, self.status), (3, self.stats), (4, self.notice), (5, self.snooze_status)):
            label = ttk.Label(dashboard, textvariable=variable, wraplength=580)
            label.grid(row=row, column=0, sticky='w', pady=3)
            self.dashboard_labels.append(label)
        def wrap_labels(event):
            for label in self.dashboard_labels:
                label.configure(wraplength=max(100, event.width - 24))
        dashboard.bind('<Configure>', wrap_labels)
        # Preview never dictates the window's requested size. Cap at 400x225.
        preview_area = ttk.Frame(dashboard, width=400, height=225)
        preview_area.grid(row=2, column=0, sticky='nsew', pady=4)
        preview_area.grid_propagate(False)
        preview_area.rowconfigure(0, weight=1)
        preview_area.columnconfigure(0, weight=1)
        self.preview = ttk.Label(preview_area, text='Camera preview', anchor='center')
        self.preview.grid(row=0, column=0, sticky='nsew')
        labels = {'camera': 'Camera index', 'distance_ratio': 'Distance ratio (>1)',
                  'posture_degrees': 'Head/shoulder tilt threshold (degrees)', 'offset_threshold': 'Sideways head offset (shoulder widths)',
                  'distance_delay': 'Too-close alert delay (seconds)', 'posture_delay': 'Posture alert delay (seconds)',
                  'duration': 'Each alarm burst duration (seconds)', 'interval': 'Quiet gap between alarm bursts (seconds)',
                  'break_minutes': 'Break reminder interval (minutes)', 'break_reset': 'Untracked time to reset break timer (seconds)',
                  'snooze_minutes': 'Snooze duration (minutes)', 'calibration_seconds': 'Calibration duration (seconds)',
                  'sound': 'Enable alarm sound', 'sound_name': 'Alarm sound'}
        for row, (key, var) in enumerate(self.vars.items()):
            ttk.Label(settings, text=labels[key]).grid(row=row, column=0, sticky='w', padx=8, pady=5)
            if key == 'sound':
                widget = ttk.Checkbutton(settings, variable=var)
            elif key == 'sound_name':
                widget = ttk.Combobox(settings, textvariable=var, values=SOUNDS, state='readonly')
            else:
                widget = ttk.Entry(settings, textvariable=var, width=24)
            widget.grid(row=row, column=1, sticky='w', padx=8)
            var.trace_add('write', self.schedule_save)
        ttk.Label(settings, text='Valid settings auto-save. Apply to running session: recalibrates; camera changes require Stop/Start.', wraplength=850).grid(row=14, column=0, columnspan=2, pady=12)
        ttk.Button(settings, text='Save / Apply settings', command=self.apply_settings).grid(row=15, column=0, sticky='w')
        ttk.Label(settings, text='Timing is approximate to camera updates. Windows supports timed looping sounds.').grid(row=16, column=0, columnspan=2, sticky='w', pady=8)
        columns = ('day',) + METRICS
        self.history_table = ttk.Treeview(history, columns=columns, show='headings')
        titles = ('Date', 'Present', 'Good posture', 'Bad posture', 'Too close', 'Distance alerts', 'Posture alerts', 'Alarm bursts', 'Break reminders')
        for col, title in zip(columns, titles):
            self.history_table.heading(col, text=title)
            self.history_table.column(col, width=105, minwidth=60, stretch=True)
        scroll = ttk.Scrollbar(history, orient='horizontal', command=self.history_table.xview)
        self.history_table.configure(xscrollcommand=scroll.set)
        self.history_table.pack(fill='both', expand=True)
        scroll.pack(fill='x')
        ttk.Button(history, text='Refresh history', command=self.refresh_history).pack(anchor='w', pady=8)
        ttk.Label(history, text='Saved about every 5 seconds and on Stop. No video or images are saved.').pack(anchor='w')
        instructions = ('1. Keep the camera fixed, with good lighting.\n\n'
                        '2. Sit upright at your preferred distance. Keep your face and both shoulders visible.\n\n'
                        '3. Press Start or Recalibrate. Stay still during calibration (at least 15 valid frames).\n\n'
                        '4. Monitoring compares your head/shoulder tilt and sideways offset to this reference.\n'
                        '   It is not a reliable forward-slouch diagnosis or a centimetre distance measurement.\n\n'
                        '5. Recalibrate after moving the camera or changing your position.\n\n'
                        'Pause stops monitoring and time counting. Snooze mutes sound only; statistics continue.\n'
                        'Tracking loss is unknown presence, not proof that you left your chair.\n'
                        'Calibration counts toward presence, but not good/bad posture. Transition intervals are unclassified.\n'
                        'A new alert is counted once per sustained episode, not on every frame.\n'
                        'Break reminders repeat after the configured tracked time; sufficient tracking loss resets the timer.\n'
                        'Stop/Start creates a new session; daily history remains. Settings are stored locally.')
        ttk.Label(guide, text=instructions, justify='left', wraplength=950).pack(anchor='nw')
        ttk.Label(outer, text='Local processing only. Close exits; Hide to tray keeps monitoring running.').pack(anchor='w')
        self.refresh_history()
        root.protocol('WM_DELETE_WINDOW', self.close)
        if enable_tray:
            self.setup_tray()
        root.after(50, self.poll)

    def schedule_save(self, *_):
        if self.save_job:
            self.root.after_cancel(self.save_job)
        self.save_job = self.root.after(600, self.auto_save)

    def auto_save(self):
        self.save_job = None
        try:
            self.settings = self.store.save({k: v.get() for k, v in self.vars.items()})
            self.notice.set('Settings saved. Apply to update an active session.')
            return True
        except (ValueError, TypeError, OSError) as exc:
            self.notice.set(f'Settings not saved: {exc}')
            return False

    def apply_settings(self):
        if self.auto_save() and self.worker and self.worker.is_alive():
            self.commands.put(('settings', self.settings.copy()))

    def start(self):
        if self.closing or (self.worker and self.worker.is_alive()) or not self.auto_save():
            return
        if self.test_alarm:
            self.test_alarm.close()
            self.test_alarm = None
        while not self.commands.empty():
            self.commands.get_nowait()
        self.stop.clear()
        self.paused = False
        self.worker = threading.Thread(target=self.run, args=(self.settings.copy(),), daemon=True)
        self.worker.start()

    def toggle_pause(self):
        if self.worker and self.worker.is_alive():
            self.commands.put(('pause', None))

    def snooze(self):
        if self.auto_save():
            self.commands.put(('snooze', self.settings['snooze_minutes'] * 60))

    def sound_test(self):
        if self.worker and self.worker.is_alive():
            self.commands.put(('test', None))
        elif self.auto_save():
            if self.test_alarm:
                self.test_alarm.close()
            self.test_alarm = self.make_alarm(self.settings)
            self.test_alarm.enabled = True
            self.test_alarm.update(True, time.monotonic())

    @staticmethod
    def make_alarm(cfg):
        return Alarm(cfg['sound'], cfg['interval'], cfg['duration'], cfg['sound_name'])

    def setup_tray(self):
        try:
            import pystray
            icon = logo(64)
            def command(name):
                return lambda icon, item: self.events.put(('action', name))
            self.tray = pystray.Icon('DeskSenseMonitor', icon, 'Desk Sense Monitor', pystray.Menu(
                pystray.MenuItem('Show', command('show'), default=True),
                pystray.MenuItem('Pause / Resume', command('pause')),
                pystray.MenuItem('Snooze', command('snooze')),
                pystray.MenuItem('Exit', command('exit'))))
            self.tray.run_detached()
        except Exception as exc:
            self.tray = None
            self.notice.set(f'Tray unavailable: {exc}. Monitoring still works while minimized.')

    def hide(self):
        if self.tray:
            self.root.withdraw()
        else:
            self.root.iconify()

    def refresh_history(self):
        try:
            rows = self.store.history()
            self.history_table.delete(*self.history_table.get_children())
            for row in rows:
                self.history_table.insert('', 'end', values=(row[0], *(duration(v) for v in row[1:5]), *(int(v) for v in row[5:])))
        except Exception as exc:
            self.notice.set(f'Cannot read history: {exc}')

    def run(self, cfg):
        cap = None
        alarm = self.make_alarm(cfg)
        monitor = Monitor(**{k: cfg[k] for k in ('distance_ratio', 'posture_degrees', 'offset_threshold', 'distance_delay', 'posture_delay', 'calibration_seconds')})
        breaks = BreakTimer(cfg['break_minutes'], cfg['break_reset'])
        break_count = 0
        snooze_until = test_until = 0
        paused = False
        previous = dict.fromkeys(METRICS, 0)
        wall = datetime.now()
        saved = last = time.monotonic()
        error = None
        try:
            import cv2
            import mediapipe as mp
            from app import measure, prepare_models
            models = self.store.directory / 'models'
            bundled = Path(__file__).parent / 'models'
            if all((bundled / n).is_file() for n in ('face_landmarker.task', 'pose_landmarker_lite.task')):
                models = bundled
            self.events.put(('status', 'Loading models and camera...'))
            prepare_models(models)
            if self.stop.is_set():
                return
            cap = cv2.VideoCapture(cfg['camera'])
            if not cap.isOpened():
                raise RuntimeError('Cannot open camera. Check permissions or change camera index.')
            vision = mp.tasks.vision
            with vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(models / 'face_landmarker.task')),
                running_mode=vision.RunningMode.VIDEO, num_faces=1)) as face, vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(models / 'pose_landmarker_lite.task')),
                running_mode=vision.RunningMode.VIDEO, num_poses=1)) as pose:
                timestamp = -1
                last = time.monotonic()
                was_present = False
                while not self.stop.is_set():
                    now = time.monotonic()
                    while not self.commands.empty():
                        name, value = self.commands.get_nowait()
                        if name == 'pause':
                            paused = not paused
                            monitor.update(None, now)
                            was_present = False
                            alarm.update(False, now)
                            test_until = 0
                        elif name == 'recalibrate':
                            monitor.reset_calibration()
                            alarm.update(False, now)
                        elif name == 'snooze':
                            snooze_until = now + value
                            test_until = 0
                            alarm.update(False, now)
                        elif name == 'test':
                            test_until = now + cfg['duration']
                            alarm.update(False, now)
                        elif name == 'settings':
                            camera = cfg['camera']
                            cfg = value.copy()
                            cfg['camera'] = camera
                            alarm.close()
                            count = alarm.count
                            alarm = self.make_alarm(cfg)
                            alarm.count = count
                            for key in ('distance_ratio', 'posture_degrees', 'offset_threshold', 'calibration_seconds'):
                                setattr(monitor, key, cfg[key])
                            monitor.distance_alert.delay = cfg['distance_delay']
                            monitor.posture_alert.delay = cfg['posture_delay']
                            monitor.reset_calibration()
                            breaks = BreakTimer(cfg['break_minutes'], cfg['break_reset'])
                    if paused:
                        monitor.update(None, now)
                        status = 'Paused - monitoring and time counting stopped'
                        alarm.enabled = cfg['sound'] or now < test_until
                        alarm.update(now < test_until, now)
                        self.stop.wait(.1)
                    else:
                        ok, frame = cap.read()
                        if not ok:
                            raise RuntimeError('Camera frame capture failed')
                        frame = cv2.flip(frame, 1)
                        timestamp = max(timestamp + 1, int(time.monotonic() * 1000))
                        rgb = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                        fr = face.detect_for_video(rgb, timestamp)
                        pr = pose.detect_for_video(rgb, timestamp)
                        measurement = measure(fr, pr, frame)
                        now = time.monotonic()
                        status = monitor.update(measurement, now)
                        if measurement is None:
                            if cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).mean() < 45:
                                status = 'Low light - improve lighting; tracking unavailable'
                            elif not fr.face_landmarks:
                                status = 'Face not visible - look toward the camera'
                            else:
                                status = 'Keep both shoulders and your face clearly in frame'
                        dt = now - last
                        present = measurement is not None
                        if 0 <= dt <= 2 and breaks.update(dt if not present or was_present else 0, present):
                            break_count += 1
                            self.events.put(('break', 'Time for a break. Stand up and move away from the screen.'))
                        was_present = present
                        active = monitor.distance_alert.active or monitor.posture_alert.active
                        alarm.enabled = cfg['sound'] or now < test_until
                        alarm.update((active and now >= snooze_until) or now < test_until, now)
                        try:
                            self.frames.put_nowait(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                        except queue.Full:
                            pass
                    last = now
                    current = snapshot(monitor, alarm, break_count)
                    if now - saved >= 5:
                        end = datetime.now()
                        persist_delta(self.store, previous, current, wall, end)
                        previous, wall, saved = current.copy(), end, now
                    current_run = now - monitor.posture_alert.since if monitor.posture_alert.since is not None else 0
                    self.events.put(('update', status, current, current_run, max(0, snooze_until - now)))
        except Exception as exc:
            error = str(exc)
        finally:
            try:
                alarm.close()
                if cap is not None:
                    cap.release()
                current = snapshot(monitor, alarm, break_count)
                persist_delta(self.store, previous, current, wall, datetime.now())
            except Exception as exc:
                error = f'{error or ""} Cleanup/history error: {exc}'
            self.events.put(('done', error))

    def poll(self):
        try:
            while True:
                event = self.events.get_nowait()
                if event[0] == 'update':
                    _, status, s, current, snooze = event
                    self.status.set(status)
                    self.stats.set(f'Present: {duration(s["present"])} | Good: {duration(s["good"])} | Bad posture: {duration(s["bad"])}\n'
                                   f'Too close: {duration(s["close_time"])} | Current bad posture: {duration(current)}\n'
                                   f'Posture alerts: {s["posture_alerts"]} | Distance alerts: {s["distance_alerts"]} | Alarm bursts: {s["alarms"]} | Break reminders: {s["breaks"]}')
                    self.snooze_status.set(f'Snoozed: {duration(snooze)} remaining' if snooze else 'Sound ready (unless disabled in settings)')
                elif event[0] == 'status':
                    self.status.set(event[1])
                elif event[0] == 'done':
                    self.status.set(event[1] or 'Session stopped. Statistics saved.')
                    self.refresh_history()
                elif event[0] == 'break':
                    self.notice.set(event[1])
                    if self.tray:
                        try:
                            self.tray.notify(event[1], 'Desk Sense - Break reminder')
                        except Exception:
                            self.root.deiconify()
                    else:
                        self.root.deiconify()
                        messagebox.showinfo('Break reminder', event[1], parent=self.root)
                elif event[0] == 'action':
                    action = event[1]
                    if action == 'show':
                        self.root.deiconify()
                        self.root.lift()
                    elif action == 'pause':
                        self.toggle_pause()
                    elif action == 'snooze':
                        self.snooze()
                    else:
                        self.close()
        except queue.Empty:
            pass
        try:
            frame = self.frames.get_nowait()
            image = Image.fromarray(frame)
            image.thumbnail((max(1, min(400, self.preview.winfo_width())), max(1, min(225, self.preview.winfo_height()))))
            self.photo = ImageTk.PhotoImage(image)
            self.preview.configure(image=self.photo, text='')
        except queue.Empty:
            pass
        if self.test_alarm and self.test_alarm.until is not None and time.monotonic() >= self.test_alarm.until:
            self.test_alarm.close()
            self.test_alarm = None
        if self.closing and (not self.worker or not self.worker.is_alive()):
            if self.tray:
                self.tray.stop()
            self.root.destroy()
            return
        self.root.after(50, self.poll)

    def close(self):
        if self.closing:
            return
        self.auto_save()
        self.closing = True
        self.stop.set()
        if self.test_alarm:
            self.test_alarm.close()
        self.status.set('Closing camera and saving history...')


if __name__ == '__main__':
    window = tk.Tk()
    try:
        DesktopApp(window)
    except Exception as exc:
        messagebox.showerror('Desk Sense Monitor', str(exc), parent=window)
        window.destroy()
    else:
        window.mainloop()
