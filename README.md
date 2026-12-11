# Desk Sense Monitor

## Desktop interface

### Installable Windows Setup.exe

The installer installs for the current Windows user (no administrator required),
adds a Start Menu shortcut and a default-selected Desktop shortcut, offers to open
the app when finished, and registers an uninstaller in Windows Installed apps.
Python is not required on the destination PC. Models are bundled for offline use.
Uninstall removes the program and shortcuts, but preserves personal history/settings.

To build, install PyInstaller into `.venv` and install [Inno Setup 6](https://jrsoftware.org/isdl.php).
Then run in PowerShell:

```powershell
.\build_installer.ps1
```

Or from Git Bash:

```bash
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ./build_installer.ps1
```

The distributable is `release/DeskSenseMonitor-Setup-1.0.0.exe`. Send just that installer;
the recipient does not need the unpacked application folder. It is not digitally signed.

### Version 1 features

- Dashboard: tracked presence, good/bad posture time, too-close time, current bad-posture
  streak, separate posture/distance alert episodes, alarm bursts and break reminders.
- Settings: separate distance/posture delays, tilt/offset sensitivity, distance ratio,
  camera, calibration duration, alarm burst duration, quiet repeat gap, Windows sound,
  sound enable, break interval/reset time and snooze duration.
- Settings auto-save after a valid edit. **Save / Apply settings** applies them during
  a session and starts recalibration. Camera changes require Stop/Start.
- Daily SQLite history is saved about every five seconds and on Stop/Exit. An abrupt
  termination may lose the most recent unsaved seconds. History survives restarts.
- **Hide to tray** keeps monitoring running; tray menu supports Show, Pause/Resume,
  Snooze and Exit. Closing the window exits rather than silently hiding it.
- Pause stops inference and time counting. Snooze mutes alarms, not statistics or
  break notifications. Sound test explicitly previews the selected sound even when muted.
- Break reminders use cumulative tracked time since the previous reminder; brief tracking
  gaps do not reset it, but the configured untracked interval does. Pause freezes it.
- Tracking guidance distinguishes missing face, missing/uncertain shoulders and low-light
  tracking failure. The calibration guide explains positioning and measurement limits.

Data lives in `%LOCALAPPDATA%/DeskSenseMonitor/` on Windows (settings JSON, history SQLite,
and downloaded models). No images or videos are stored. Timing is observation-based:
only intervals bracketed by valid samples count, and gaps over two seconds are excluded.
Calibration counts toward presence but not posture classification; transition intervals
are unclassified. Presence means tracked face **and** shoulders, not proof of sitting.
Too-close time overlaps posture time and must not be added to it. Time crossing local
midnight is proportionally split between days; alert events belong to the detection date.
Alarm bursts stop when the condition clears, tracking is lost, monitoring pauses, or sound
is snoozed/disabled. Burst duration and repeat gaps are checked at camera-update cadence;
actual sound onset/length depends on Windows audio and processing speed. Non-Windows
systems use a terminal bell rather than a duration-controlled Windows sound.

Launch the desktop application after installing the requirements:

```powershell
.\.venv\Scripts\python.exe desktop.py
```

The desktop window includes live camera preview, Start/Stop, Recalibrate, camera index,
distance-ratio and sound settings, plus a session summary. Settings apply to the next
session. Detection runs in a background thread so the controls remain responsive.
Models already present in `models/` are reused; otherwise they are downloaded to
the user's local application data directory on first use.

To build a Windows executable (optional, requires PyInstaller):

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --windowed --onedir --name DeskSenseMonitor --icon assets/app.ico --collect-all mediapipe --collect-all pystray --add-data "models;models" desktop.py
```

Distribute the complete generated `dist/DeskSenseMonitor/` directory. This build command
includes the local models for offline first launch. The logo is used in the header,
window and tray; `assets/app.ico` sets the executable icon. Rebuild an existing executable
to see the new icon. Run `python branding.py` to regenerate the PNG/ICO assets.
The executable build and real-camera desktop flow must be verified on the target PC.

ওয়েবক্যাম দিয়ে চোখের বাইরের কোণার দূরত্ব এবং মাথা-কাঁধের ভঙ্গি পর্যবেক্ষণ করে। OpenCV UI ও MediaPipe **Tasks Face Landmarker / Pose Landmarker** ব্যবহার করা হয়েছে।

## ইনস্টলেশন (Windows PowerShell)

Python **3.11 বা 3.12 (64-bit)** ব্যবহার করুন। Python 3.14-এ প্রয়োজনীয় MediaPipe wheel নাও পাওয়া যেতে পারে।

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

প্রথম চালুতে Google-এর public model storage থেকে দুটি `.task` মডেল স্বয়ংক্রিয়ভাবে `models/` ফোল্ডারে ডাউনলোড হবে; এজন্য ইন্টারনেট প্রয়োজন। পরবর্তীবার স্থানীয় মডেল ব্যবহৃত হবে। বিকল্পভাবে [app.py](./app.py)-এর `MODEL_URLS` থেকে মডেল দুটি ডাউনলোড করে একই নামে রাখুন। ভিডিও রেকর্ড বা আপলোড করা হয় না; inference স্থানীয়ভাবে চলে।

## ব্যবহার

Distance বা posture alert সক্রিয় হলে Windows notification sound বাজবে এবং alert চললে প্রতি ৩ সেকেন্ডে আবার বাজবে। ভিডিও আটকে যায় না। Speaker volume ও Windows system sounds চালু রাখুন। শব্দ বন্ধ রেখে চালাতে `python app.py --mute` ব্যবহার করুন। Windows ছাড়া terminal bell ব্যবহৃত হয়; সেটির শব্দ terminal settings-এর ওপর নির্ভরশীল।

1. ক্যামেরা স্থির রাখুন, পর্যাপ্ত আলোতে মুখ ও দুই কাঁধ ফ্রেমে রাখুন। একজন ব্যবহারকারী থাকবেন।
2. শুরুতে স্বাভাবিক দূরত্বে সোজা হয়ে অন্তত ৩ সেকেন্ড স্থির বসুন। কমপক্ষে ১৫টি বৈধ নমুনার median থেকে reference নেওয়া হবে। ক্যালিব্রেশনে tracking হারালে সংগ্রহ আবার শুরু হবে।
3. চোখের বাইরের কোণা (landmarks 33 ও 263)-এর পিক্সেল দূরত্ব reference-এর চেয়ে ২০% বেশি হলে এবং টানা ২ সেকেন্ড থাকলে **Please sit back** দেখাবে।
4. চোখের রেখা দিয়ে মাথা কাত হওয়া, কাঁধের রেখার কোণ এবং কাঁধের মাঝখান থেকে মাথার আনুভূমিক সরণ পরিমাপ করা হয়। Reference থেকে কোণ ১২ ডিগ্রির বেশি বা shoulder-width-normalized সরণ ০.১৫-এর বেশি হলে টানা ২ সেকেন্ড পর **Adjust your posture** দেখাবে।
5. **R** দিয়ে নতুন reference নিন। **Q**, window close বা Ctrl+C দিয়ে বন্ধ করুন। কীবোর্ড শর্টকাটের জন্য ভিডিও উইন্ডোতে focus দিন।

একই সতর্কতা প্রতি ফ্রেমে গণনা হয় না—প্রতিটি নতুন sustained episode একবার গণনা হয়। একই সময়ে distance ও posture alert হলে দুটি গণনা হবে। Tracking হারালে pending ও active alert reset হয়। Recalibration-এ সেশনের মোট পরিসংখ্যান অক্ষুণ্ণ থাকে।

কনসোল সামারিতে মোট সময়, মোট alert episode, বৈধ face+pose নমুনায় চোখের দূরত্বের গড় ও সর্বোচ্চ মান থাকবে (ক্যালিব্রেশনসহ)। গড়টি frame-sample average, time-weighted নয়।

### অপশন

```powershell
.\.venv\Scripts\python.exe app.py --camera 1 --distance-ratio 1.25
.\.venv\Scripts\python.exe app.py --models-dir .\models
```

ক্যামেরা না খুললে Windows camera privacy permissions, অন্য অ্যাপের camera ব্যবহার এবং camera index পরীক্ষা করুন। GUI-এর জন্য `opencv-python` প্রয়োজন; headless সংস্করণ নয়।

## মডিউল ও যাচাই

- [app.py](./app.py): মডেল ডাউনলোড, webcam, landmarks, UI ও summary।
- [monitor.py](./monitor.py): ক্যালিব্রেশন, সময়ভিত্তিক alert এবং statistics; camera dependency নেই।
- [test_monitor.py](./test_monitor.py): alert timing, episode count, tracking loss ও recalibration পরীক্ষা।

```powershell
python -m unittest -v
```

এটি relative ergonomic reminder, সেন্টিমিটারে দূরত্ব মাপার বা চিকিৎসাগত posture diagnosis-এর টুল নয়। ক্যামেরা নড়লে, resolution বদলালে বা অবস্থান বদলালে পুনরায় ক্যালিব্রেট করুন। মুখ ঘোরানো, আড়াল বা আলো কম থাকলে পরিমাপ কম নির্ভরযোগ্য হতে পারে।
