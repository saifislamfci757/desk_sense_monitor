# Desk Sense Monitor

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
