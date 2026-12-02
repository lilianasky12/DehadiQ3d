"""English / Urdu (اردو) support for DehadiQ.

How it works
------------
* The visitor's language is kept in a small cookie (``dq_lang``) set by ``/lang/<code>``.
  A separate cookie is used on purpose: ``session.clear()`` at login/logout must not
  reset the language.
* Templates stay written in English.  When the language is Urdu, ``translate_html``
  swaps every visible text node (and placeholder / title / aria-label) that appears in
  ``UR`` for its Urdu version.  Anything that is not in the dictionary (names, job
  titles typed by users, numbers) is left exactly as stored in the database.
* To translate a new sentence add ONE line to ``UR`` -- no template edits needed.
* ``js_strings()`` gives the 3D homepage the Urdu labels it needs for panels that
  are drawn by JavaScript.
"""

import html as _html
import re

LANGS = {"en": "English", "ur": "اردو"}
DEFAULT_LANG = "en"
RTL = {"ur"}

UR = {
    # ---- brand / navigation -------------------------------------------------
    "DehadiQ": "دہاڑی کیو", "Dehadi": "دہاڑی",
    "Home": "ہوم", "About Us": "ہمارے بارے میں", "About": "تعارف", "Services": "خدمات",
    "Find Workers": "کاریگر تلاش کریں", "Jobs": "کام", "Contact": "رابطہ",
    "Login": "لاگ اِن", "Register": "رجسٹر کریں", "Logout": "لاگ آؤٹ",
    "Wage Estimator": "اجرت کا اندازہ", "Disputes": "تنازعات", "Notifications": "اطلاعات",
    "Payments": "ادائیگیاں", "Attendance": "حاضری", "Reports": "رپورٹس",
    "Dashboard": "ڈیش بورڈ", "Manage Applications": "درخواستیں سنبھالیں",
    "Employers": "آجر", "Workers": "کاریگر", "Insights": "اعداد و شمار",
    "Create Account": "اکاؤنٹ بنائیں", "Back to Home": "ہوم پر واپس", "Back to Find Workers": "← کاریگروں کی فہرست پر واپس",
    "← Back to Find Workers": "← کاریگروں کی فہرست پر واپس",
    "Language": "زبان", "English": "English", "Urdu": "اردو",
    # ---- classic home page --------------------------------------------------
    "Daily Wage Work Platform for Pakistan": "پاکستان کے لیے دہاڑی مزدوری کا پلیٹ فارم",
    "Find Skilled Workers": "ہنرمند کاریگر تلاش کریں", "in Minutes.": "منٹوں میں۔",
    "DehadiQ connects employers with skilled daily-wage workers. Find nearby talent, share work opportunities and make daily work management easier.":
        "دہاڑی کیو آجروں کو ہنرمند دہاڑی دار کاریگروں سے ملاتا ہے۔ قریبی کاریگر تلاش کریں، کام کے مواقع شیئر کریں اور روزانہ کے کام کا انتظام آسان بنائیں۔",
    "Get Started": "شروع کریں", "Explore Skills": "ہنر دیکھیں",
    "✓ Simple registration": "✓ آسان رجسٹریشن", "✓ Local work opportunities": "✓ مقامی کام کے مواقع",
    "✓ Multiple skill categories": "✓ مختلف ہنر کے زمرے",
    "Popular work categories": "مقبول کام کے زمرے",
    "Electrician": "الیکٹریشن", "Mason": "مستری", "Plumber": "پلمبر", "Painter": "پینٹر",
    "Carpenter": "بڑھئی", "Cleaner": "صفائی کرنے والا", "Welder": "ویلڈر",
    "AC Technician": "اے سی ٹیکنیشن", "General Labor": "عام مزدور",
    "Electrical installation and repair": "بجلی کی تنصیب اور مرمت", "Brickwork and construction": "اینٹوں کا کام اور تعمیرات",
    "Water pipes and plumbing": "پانی کے پائپ اور پلمبنگ", "View all categories →": "تمام زمرے دیکھیں ←",
    "For Employers": "آجروں کے لیے", "Find workers for your daily projects.": "اپنے روزانہ کے کاموں کے لیے کاریگر تلاش کریں۔",
    "For Workers": "کاریگروں کے لیے", "Discover work that matches your skills.": "اپنے ہنر کے مطابق کام تلاش کریں۔",
    "For Supervisors": "نگرانوں کے لیے", "Support work and attendance management.": "کام اور حاضری کے انتظام میں مدد۔",
    "WHO WE ARE": "ہم کون ہیں", "About DehadiQ": "دہاڑی کیو کے بارے میں",
    "DehadiQ is an AI-based daily wage labor management platform designed for Pakistan. It aims to make it easier for employers to find skilled workers and for workers to access suitable daily employment opportunities.":
        "دہاڑی کیو پاکستان کے لیے بنایا گیا مصنوعی ذہانت پر مبنی دہاڑی مزدوری کے انتظام کا پلیٹ فارم ہے۔ اس کا مقصد آجروں کے لیے ہنرمند کاریگر تلاش کرنا اور کاریگروں کے لیے مناسب روزانہ روزگار تک رسائی آسان بنانا ہے۔",
    "Our Mission": "ہمارا مشن", "To make daily employment more accessible, organized and transparent for workers and employers.":
        "کاریگروں اور آجروں کے لیے روزانہ روزگار کو زیادہ آسان، منظم اور شفاف بنانا۔",
    "Our Vision": "ہمارا وژن", "To build a trusted digital network where skills connect with local work opportunities.":
        "ایک قابلِ اعتماد ڈیجیٹل نیٹ ورک بنانا جہاں ہنر مقامی کام کے مواقع سے جڑیں۔",
    "Our Commitment": "ہمارا عہد", "To support fair communication, clear work details and better daily work records.":
        "منصفانہ رابطے، کام کی واضح تفصیلات اور روزانہ کام کے بہتر ریکارڈ کی حمایت کرنا۔",
    "WHAT WE OFFER": "ہم کیا پیش کرتے ہیں", "Our Services": "ہماری خدمات",
    "Tools designed to support the daily hiring and labor management process.": "روزانہ بھرتی اور مزدوروں کے انتظام کے لیے بنائے گئے اوزار۔",
    "Worker Search": "کاریگر کی تلاش", "Search workers by skill and location.": "ہنر اور مقام کے مطابق کاریگر تلاش کریں۔",
    "Job Posting": "کام کا اشتہار", "Share job requirements and work details.": "کام کی ضروریات اور تفصیلات شیئر کریں۔",
    "Location Matching": "مقام کے مطابق ملاپ", "Find workers around the job location.": "کام کی جگہ کے آس پاس کاریگر تلاش کریں۔",
    "Attendance Records": "حاضری کا ریکارڈ", "Maintain work hours and attendance records.": "کام کے اوقات اور حاضری کا ریکارڈ رکھیں۔",
    "Wage Management": "اجرت کا انتظام", "Keep daily wage and payment records organized.": "روزانہ اجرت اور ادائیگی کا ریکارڈ منظم رکھیں۔",
    "Voice Support": "آواز کی سہولت", "Support voice-based job details for easier communication.": "آسان رابطے کے لیے آواز میں کام کی تفصیل۔",
    "Note: Some smart services are planned features and will be enabled as development progresses.":
        "نوٹ: کچھ سمارٹ خدمات منصوبہ بند فیچرز ہیں اور ترقی کے ساتھ شامل کی جائیں گی۔",
    "SKILLED LABOR": "ہنرمند مزدور", "Explore Work Categories": "کام کے زمرے دیکھیں",
    "Different skills for different project needs.": "مختلف ضروریات کے لیے مختلف ہنر۔",
    "Electrical work and repairs": "بجلی کا کام اور مرمت", "Water pipes and fittings": "پانی کے پائپ اور فٹنگ",
    "Painting and wall finishing": "رنگ و روغن اور دیواروں کی فنشنگ", "Woodwork and furniture": "لکڑی کا کام اور فرنیچر",
    "Site and general cleaning": "سائٹ اور عمومی صفائی", "Metal joining and fabrication": "دھات جوڑنا اور تیاری",
    "AC installation and repair": "اے سی کی تنصیب اور مرمت",
    "GET STARTED": "آغاز کریں", "How DehadiQ Works": "دہاڑی کیو کیسے کام کرتا ہے",
    "A simple process to bring workers and employers together.": "کاریگروں اور آجروں کو ملانے کا آسان طریقہ۔",
    "Create an Account": "اکاؤنٹ بنائیں", "Register using the relevant account type.": "متعلقہ اکاؤنٹ کی قسم کے ساتھ رجسٹر کریں۔",
    "Post or Find Work": "کام شائع کریں یا تلاش کریں", "Employers post jobs and workers explore opportunities.": "آجر کام شائع کرتے ہیں اور کاریگر مواقع دیکھتے ہیں۔",
    "Connect": "رابطہ کریں", "Review suitable skills and job requirements.": "مناسب ہنر اور کام کی ضروریات دیکھیں۔",
    "Work & Manage": "کام اور انتظام", "Keep work, attendance and wage details organized.": "کام، حاضری اور اجرت کی تفصیل منظم رکھیں۔",
    "Ready to get started?": "شروع کرنے کے لیے تیار ہیں؟", "Join DehadiQ and connect skills with daily work opportunities.":
        "دہاڑی کیو سے جڑیں اور ہنر کو روزانہ کام کے مواقع سے ملائیں۔",
    "Explore Jobs": "کام دیکھیں", "Create Your Account": "اپنا اکاؤنٹ بنائیں",
    "GET IN TOUCH": "رابطے میں رہیں", "Contact Us": "ہم سے رابطہ کریں",
    "For questions or support, use the contact details provided by the DehadiQ project team.": "سوالات یا مدد کے لیے دہاڑی کیو ٹیم کی فراہم کردہ رابطہ تفصیلات استعمال کریں۔",
    "Email": "ای میل", "Contact details will be added by the project administrator.": "رابطے کی تفصیلات پروجیکٹ ایڈمنسٹریٹر شامل کرے گا۔",
    "Location": "مقام", "Pakistan": "پاکستان",
    "Connecting skills with daily work opportunities across Pakistan.": "پورے پاکستان میں ہنر کو روزانہ کام کے مواقع سے جوڑ رہے ہیں۔",
    "© 2026 DehadiQ. All rights reserved.": "© 2026 دہاڑی کیو۔ جملہ حقوق محفوظ ہیں۔", "© 2026 DehadiQ": "© 2026 دہاڑی کیو",
    # ---- attendance / applications -----------------------------------------
    "WORK RECORDS": "کام کا ریکارڈ", "Attendance & Working Hours": "حاضری اور کام کے اوقات",
    "Recorded hours are subject to employer verification.": "درج شدہ اوقات آجر کی تصدیق سے مشروط ہیں۔",
    "Check In": "حاضری لگائیں", "Check Out": "چھٹی کریں", "Verify Hours": "اوقات کی تصدیق کریں",
    "No accepted work records": "منظور شدہ کام کا کوئی ریکارڈ نہیں", "Records appear after an application is accepted.": "درخواست منظور ہونے کے بعد ریکارڈ یہاں نظر آئے گا۔",
    "Optional note": "اختیاری نوٹ", "Reject": "مسترد کریں", "Accept": "قبول کریں", "Decline": "انکار کریں",
    "Send demo voice offer": "آزمائشی صوتی پیشکش بھیجیں", "No applications yet": "ابھی کوئی درخواست نہیں",
    "Applicants will appear here when workers apply.": "جب کاریگر درخواست دیں گے تو یہاں نظر آئیں گے۔",
    "EMPLOYER WORKSPACE": "آجر کا ورک اسپیس", "Review applicants for jobs posted from your account.": "اپنے اکاؤنٹ سے شائع کردہ کاموں کے امیدوار دیکھیں۔",
    # ---- disputes -----------------------------------------------------------
    "Payment Dispute Resolution": "ادائیگی کے تنازعات کا حل", "Raise a dispute": "تنازعہ درج کریں", "Payment record": "ادائیگی کا ریکارڈ",
    "Reason": "وجہ", "Payment not received": "ادائیگی موصول نہیں ہوئی", "Incorrect wage amount": "اجرت کی رقم غلط ہے",
    "Overtime disagreement": "اوور ٹائم پر اختلاف", "Work completion disagreement": "کام مکمل ہونے پر اختلاف", "Other": "دیگر",
    "Details": "تفصیل", "Submit dispute": "تنازعہ جمع کرائیں", "Dispute cases": "تنازعات کے کیس", "No disputes found.": "کوئی تنازعہ نہیں ملا۔",
    "Under review": "زیرِ جائزہ", "Resolved": "حل شدہ", "Rejected": "مسترد", "Update case": "کیس اپ ڈیٹ کریں", "Resolution note": "حل کا نوٹ",
    # ---- employer dashboard -------------------------------------------------
    "Payment Records": "ادائیگی کے ریکارڈ", "Job Records": "کاموں کا ریکارڈ", "Available Labor": "دستیاب کاریگر", "Applications": "درخواستیں",
    "QUICK ACCESS": "فوری رسائی", "DATABASE CONNECTED": "ڈیٹا بیس منسلک ہے", "Post a Job": "کام شائع کریں",
    "Create a work requirement": "کام کی ضرورت بنائیں", "Search the worker directory": "کاریگروں کی فہرست میں تلاش کریں",
    "Manage Jobs": "کام سنبھالیں", "View published job listings": "شائع شدہ کاموں کی فہرست دیکھیں",
    "Record wages and payment status": "اجرت اور ادائیگی کی حالت درج کریں", "Review work hours": "کام کے اوقات دیکھیں",
    "Accept or reject applicants": "امیدواروں کو قبول یا مسترد کریں", "WORK MANAGEMENT": "کام کا انتظام",
    "Post New Work": "نیا کام شائع کریں", "JOB MANAGEMENT": "کاموں کا انتظام", "Create a work opportunity": "کام کا موقع بنائیں",
    "Post work details and find suitable daily-wage workers.": "کام کی تفصیل لکھیں اور مناسب دہاڑی دار کاریگر تلاش کریں۔",
    "View Jobs Directory": "کاموں کی فہرست دیکھیں", "LABOR SEARCH": "کاریگر کی تلاش", "Find Nearby Workers": "قریبی کاریگر تلاش کریں",
    "Find available workers near your work location according to their skills.": "اپنے کام کی جگہ کے قریب ہنر کے مطابق دستیاب کاریگر تلاش کریں۔",
    "Select Required Skill": "مطلوبہ ہنر منتخب کریں", "All Skills": "تمام ہنر", "📍 Use My Location": "📍 میرا مقام استعمال کریں",
    "📍 Location not selected": "📍 مقام منتخب نہیں", "🔎 Find Nearby Workers": "🔎 قریبی کاریگر تلاش کریں",
    "Open Worker Directory": "کاریگروں کی فہرست کھولیں", "Nearby Labor Map": "قریبی کاریگروں کا نقشہ",
    # ---- worker directory / jobs -------------------------------------------
    "SKILLED LABOR DIRECTORY": "ہنرمند کاریگروں کی فہرست", "Search registered, phone-verified workers by skill, area and experience.":
        "ہنر، علاقے اور تجربے کے مطابق رجسٹرڈ اور فون سے تصدیق شدہ کاریگر تلاش کریں۔",
    "Search worker or area": "کاریگر یا علاقہ تلاش کریں", "Category": "زمرہ", "All categories": "تمام زمرے", "Experience": "تجربہ",
    "Any experience": "کوئی بھی تجربہ", "1+ years": "1+ سال", "3+ years": "3+ سال", "5+ years": "5+ سال", "Clear Filters": "فلٹر صاف کریں",
    "WORKER PROFILES": "کاریگروں کی پروفائلز", "LIVE DATABASE": "لائیو ڈیٹا بیس", "View Profile": "پروفائل دیکھیں",
    "No matching registered workers": "کوئی مطابقت رکھنے والا کاریگر نہیں", "Try changing your search or check back when more workers register.":
        "تلاش تبدیل کریں یا مزید کاریگروں کے رجسٹر ہونے پر دوبارہ دیکھیں۔",
    "Search by name or location...": "نام یا مقام سے تلاش کریں...", "DAILY WORK OPPORTUNITIES": "روزانہ کام کے مواقع", "Available Jobs": "دستیاب کام",
    "Explore current daily-wage opportunities posted by DehadiQ employers.": "دہاڑی کیو کے آجروں کے شائع کردہ موجودہ کام دیکھیں۔",
    "Search jobs": "کام تلاش کریں", "JOB LISTINGS": "کاموں کی فہرست", "Apply for Job": "کام کے لیے درخواست دیں",
    "Worker account required to apply": "درخواست کے لیے کاریگر اکاؤنٹ درکار ہے", "Login to Apply": "درخواست کے لیے لاگ اِن کریں",
    "No matching jobs": "کوئی مطابقت رکھنے والا کام نہیں", "Try another keyword or category, or check back later.": "کوئی اور لفظ یا زمرہ آزمائیں یا بعد میں دیکھیں۔",
    "Search job title or location...": "کام کا عنوان یا مقام تلاش کریں...",
    # ---- labor dashboard ---------------------------------------------------
    "LABOR DASHBOARD": "کاریگر ڈیش بورڈ", "Find suitable daily work opportunities and manage your work profile.": "مناسب روزانہ کام تلاش کریں اور اپنی پروفائل سنبھالیں۔",
    "Completed Work": "مکمل شدہ کام", "Update approximate GPS location": "تقریباً جی پی ایس مقام اپ ڈیٹ کریں", "Share current location": "موجودہ مقام شیئر کریں",
    "Location is used for nearby job matching. You control browser permission.": "مقام قریبی کاموں کے ملاپ کے لیے استعمال ہوتا ہے۔ براؤزر کی اجازت آپ کے اختیار میں ہے۔",
    "Save location": "مقام محفوظ کریں", "WORK OPPORTUNITIES": "کام کے مواقع", "Find Work": "کام تلاش کریں", "LIVE JOBS": "لائیو کام",
    "View & Apply": "دیکھیں اور درخواست دیں", "No matching jobs yet": "ابھی کوئی مناسب کام نہیں", "New jobs matching your skill will appear here.": "آپ کے ہنر کے مطابق نئے کام یہاں نظر آئیں گے۔",
    "Browse All Jobs": "تمام کام دیکھیں", "My Attendance & Work Hours": "میری حاضری اور کام کے اوقات", "Voice / IVR Job Offers": "آواز / آئی وی آر کی پیشکشیں",
    "No pending voice offers.": "کوئی زیرِ التوا صوتی پیشکش نہیں۔", "My Applications": "میری درخواستیں", "You have not applied for any jobs yet.": "آپ نے ابھی کسی کام کے لیے درخواست نہیں دی۔",
    "YOUR PROFILE": "آپ کی پروفائل", "Labor Profile": "کاریگر پروفائل", "Skill": "ہنر", "year(s)": "سال", "Area": "علاقہ", "Phone": "فون", "✓ Verified": "✓ تصدیق شدہ", "CNIC": "شناختی کارڈ",
    "Registration Details": "رجسٹریشن کی تفصیلات", "Profile editing will be added in a later phase. Job applications are now saved in the database.":
        "پروفائل میں ترمیم بعد کے مرحلے میں شامل ہوگی۔ کام کی درخواستیں اب ڈیٹا بیس میں محفوظ ہوتی ہیں۔",
    # ---- login --------------------------------------------------------------
    "Welcome Back": "خوش آمدید", "Login to your DehadiQ account": "اپنے دہاڑی کیو اکاؤنٹ میں لاگ اِن کریں", "Email or Phone Number": "ای میل یا فون نمبر",
    "Password": "پاس ورڈ", "Don't have an account?": "اکاؤنٹ نہیں ہے؟", "Email or 03XX-XXXXXXX": "ای میل یا 03XX-XXXXXXX", "Enter your password": "اپنا پاس ورڈ لکھیں",
    "Demo accounts": "آزمائشی اکاؤنٹس", "Tap a row to fill the login form.": "لاگ اِن فارم بھرنے کے لیے کسی قطار پر ٹیپ کریں۔",
    "Demo worker": "آزمائشی کاریگر", "Demo employer": "آزمائشی آجر", "Demo admin": "آزمائشی ایڈمن",
    "Use": "استعمال کریں",
    # ---- payments -----------------------------------------------------------
    "Record wages after attendance is verified. This ledger does not transfer funds.": "حاضری کی تصدیق کے بعد اجرت درج کریں۔ یہ ریکارڈ رقم منتقل نہیں کرتا۔",
    "Create payment record": "ادائیگی کا ریکارڈ بنائیں", "Daily wage (PKR)": "روزانہ اجرت (PKR)", "Overtime amount (PKR)": "اوور ٹائم رقم (PKR)", "Method": "طریقہ",
    "Cash": "نقد", "Bank": "بینک", "Mobile wallet": "موبائل والٹ", "Save payment record": "ادائیگی کا ریکارڈ محفوظ کریں",
    "No verified attendance awaiting payment.": "ادائیگی کا منتظر کوئی تصدیق شدہ حاضری ریکارڈ نہیں۔", "Payment history": "ادائیگی کی تاریخ",
    "Mark as paid": "ادا شدہ نشان زد کریں", "No payment records yet.": "ابھی ادائیگی کا کوئی ریکارڈ نہیں۔", "Open payment disputes": "ادائیگی کے تنازعات کھولیں",
    # ---- post job ------------------------------------------------------------
    "Fill in the details of the daily-wage work you want to offer.": "جو دہاڑی کا کام دینا چاہتے ہیں اس کی تفصیل بھریں۔",
    "Employer notice:": "آجر کے لیے نوٹ:", "Please provide accurate work details. Published jobs will be visible in the jobs directory.": "براہِ کرم کام کی درست تفصیل دیں۔ شائع شدہ کام فہرست میں نظر آئیں گے۔",
    "Please correct these details:": "براہِ کرم یہ تفصیلات درست کریں:", "Job Title *": "کام کا عنوان *", "Select Category *": "زمرہ منتخب کریں *", "Choose a skill": "ہنر منتخب کریں",
    "Work Description *": "کام کی تفصیل *", "Keep the description clear and simple.": "تفصیل واضح اور آسان رکھیں۔", "Work Area / Location *": "کام کا علاقہ / مقام *",
    "Upload Work Image": "کام کی تصویر اپ لوڈ کریں", "(Optional)": "(اختیاری)", "Add a work photo": "کام کی تصویر شامل کریں", "JPG, PNG or WebP image": "JPG، PNG یا WebP تصویر",
    "Choose Image": "تصویر منتخب کریں", "Remove image": "تصویر ہٹائیں", "Voice Message": "صوتی پیغام", "Record work details": "کام کی تفصیل ریکارڈ کریں",
    "Tap the microphone to start": "شروع کرنے کے لیے مائیکروفون دبائیں", "Recorded voice message will be uploaded with the job when you submit the form.": "ریکارڈ شدہ آواز فارم جمع کرانے پر کام کے ساتھ اپ لوڈ ہوگی۔",
    "Work Start Date": "کام شروع ہونے کی تاریخ", "Workers Required *": "مطلوبہ کاریگر *", "Daily Wage (PKR)": "روزانہ اجرت (PKR)", "Working Hours": "کام کے اوقات",
    "Select working hours": "کام کے اوقات منتخب کریں", "4 hours": "4 گھنٹے", "6 hours": "6 گھنٹے", "8 hours": "8 گھنٹے", "10 hours": "10 گھنٹے", "To be discussed": "طے کیا جائے گا",
    "View Jobs": "کام دیکھیں", "➤ &nbsp; Post Job": "➤ کام شائع کریں", "➤ Post Job": "➤ کام شائع کریں", "e.g. Wall Repair": "مثلاً دیوار کی مرمت",
    "Describe the work, tools or experience required...": "کام، اوزار یا مطلوبہ تجربے کی تفصیل لکھیں...", "e.g. Shalimar Garden, Lahore": "مثلاً شالیمار گارڈن، لاہور", "Start voice recording": "آواز ریکارڈ کرنا شروع کریں",
    # ---- register ------------------------------------------------------------
    "Join DehadiQ today": "آج ہی دہاڑی کیو سے جڑیں", "Please fix the following:": "براہِ کرم درج ذیل درست کریں:", "Full Name": "پورا نام", "Email Address": "ای میل ایڈریس",
    "CNIC Number": "شناختی کارڈ نمبر", "13 digits. Each CNIC can be used for one account only.": "13 ہندسے۔ ایک شناختی کارڈ سے صرف ایک اکاؤنٹ بن سکتا ہے۔", "Mobile Number": "موبائل نمبر",
    "We will send a 6-digit code to this number to verify it.": "تصدیق کے لیے اس نمبر پر 6 ہندسوں کا کوڈ بھیجا جائے گا۔",
    "At least 8 characters. Do not start or end it with a space.": "کم از کم 8 حروف۔ شروع یا آخر میں خالی جگہ نہ ہو۔", "Select Role": "کردار منتخب کریں", "Select your role": "اپنا کردار منتخب کریں",
    "Labor": "کاریگر", "Admin": "ایڈمن", "Employee": "آجر / ملازم", "Admin Authorization Code": "ایڈمن اجازت کوڈ", "Admin accounts need a code from the system owner.": "ایڈمن اکاؤنٹ کے لیے سسٹم مالک کا کوڈ درکار ہے۔",
    "Your Skill": "آپ کا ہنر", "Select your skill": "اپنا ہنر منتخب کریں", "Years of Experience": "تجربے کے سال", "Your Location": "آپ کا مقام", "📍 Detect My Location": "📍 میرا مقام معلوم کریں",
    "Click the button to detect your location.": "مقام معلوم کرنے کے لیے بٹن دبائیں۔", "Area / City": "علاقہ / شہر", "Filled in automatically when your location is detected. You can edit it.": "مقام ملنے پر خود بخود بھر جاتا ہے۔ آپ ترمیم کر سکتے ہیں۔",
    "Already have an account?": "پہلے سے اکاؤنٹ ہے؟", "Enter your full name": "اپنا پورا نام لکھیں", "Enter your email": "اپنی ای میل لکھیں", "Create a password": "پاس ورڈ بنائیں",
    "Provided by the DehadiQ system owner": "دہاڑی کیو کے سسٹم مالک کی طرف سے", "e.g. Gulberg, Lahore": "مثلاً گلبرگ، لاہور",
    # ---- reports / verify / estimator / profile -----------------------------
    "System Reports": "سسٹم رپورٹس", "Summary counts and recorded payment totals from the local SQLite database.": "مقامی ڈیٹا بیس سے خلاصہ گنتی اور ادائیگیوں کا مجموعہ۔", "Manage disputes": "تنازعات سنبھالیں",
    "Verify Your Phone": "اپنا فون تصدیق کریں", "Enter the 6-digit code sent to": "بھیجا گیا 6 ہندسوں کا کوڈ لکھیں:", "Verification Code": "تصدیقی کوڈ", "The code is valid for 5 minutes.": "کوڈ 5 منٹ تک درست ہے۔",
    "Verify": "تصدیق کریں", "Send a new code": "نیا کوڈ بھیجیں", "Wrong number or email?": "نمبر یا ای میل غلط ہے؟", "Register again": "دوبارہ رجسٹر کریں",
    "SMART WAGE ESTIMATE": "اجرت کا سمارٹ اندازہ", "Daily Wage Estimator": "روزانہ اجرت کا اندازہ", "Get an indicative PKR range based on trade, experience and area.": "ہنر، تجربے اور علاقے کی بنیاد پر روپوں میں اندازاً رینج حاصل کریں۔",
    "Work category": "کام کا زمرہ", "Area / city": "علاقہ / شہر", "Experience (years)": "تجربہ (سال)", "Estimate Daily Wage": "روزانہ اجرت کا اندازہ لگائیں", "Estimated range": "اندازاً رینج",
    "This is a rule-based academic prototype, not a trained AI model or live market survey. Agree the final wage before work starts.": "یہ قواعد پر مبنی تعلیمی نمونہ ہے، تربیت یافتہ اے آئی ماڈل یا مارکیٹ سروے نہیں۔ کام شروع ہونے سے پہلے حتمی اجرت طے کریں۔",
    "e.g. Lahore, Shalimar": "مثلاً لاہور، شالیمار", "REGISTERED WORKER": "رجسٹرڈ کاریگر", "WORK EXPERIENCE": "کام کا تجربہ", "Years": "سال", "SKILL SUMMARY": "ہنر کا خلاصہ", "LOCATION": "مقام",
    "General work area supplied during registration.": "رجسٹریشن کے دوران دیا گیا عمومی کام کا علاقہ۔", "Go to Login": "لاگ اِن پر جائیں",
    "For privacy, worker phone numbers and CNIC details are not displayed publicly. Employer contact workflow will be added in a later phase.": "رازداری کے لیے کاریگروں کے فون نمبر اور شناختی کارڈ کی تفصیل عام نہیں دکھائی جاتی۔ آجر سے رابطے کا طریقہ بعد میں شامل ہوگا۔",
    "No notifications yet.": "ابھی کوئی اطلاع نہیں۔", "Page not found.": "صفحہ نہیں ملا۔", "Something went wrong on our side. Please try again.": "ہماری طرف سے کوئی مسئلہ ہوا۔ براہِ کرم دوبارہ کوشش کریں۔",
    "This page does not accept that request.": "یہ صفحہ اس درخواست کو قبول نہیں کرتا۔",
    "Welcome,": "خوش آمدید،", "available": "دستیاب", "Available": "دستیاب", "unavailable": "غیر دستیاب",
    "pending": "زیرِ التوا", "accepted": "منظور", "rejected": "مسترد", "recorded": "درج شدہ", "paid": "ادا شدہ", "open": "کھلا", "closed": "بند", "completed": "مکمل",
    "checked_in": "حاضر", "submitted": "جمع شدہ", "verified": "تصدیق شدہ", "withdrawn": "واپس لی گئی",
    # ---- flash / error messages from the server -----------------------------
    "You have been logged out.": "آپ لاگ آؤٹ ہو گئے ہیں۔", "Please log in to continue.": "جاری رکھنے کے لیے لاگ اِن کریں۔", "Please log in first.": "پہلے لاگ اِن کریں۔",
    "Incorrect email / phone number or password.": "ای میل / فون نمبر یا پاس ورڈ غلط ہے۔", "Please enter your email or phone number and your password.": "اپنی ای میل یا فون نمبر اور پاس ورڈ لکھیں۔",
    "Please verify your phone number to continue.": "جاری رکھنے کے لیے اپنا فون نمبر تصدیق کریں۔", "Account created. Please verify your phone number to finish.": "اکاؤنٹ بن گیا۔ مکمل کرنے کے لیے فون نمبر کی تصدیق کریں۔",
    "Phone number verified. You can log in now.": "فون نمبر کی تصدیق ہو گئی۔ اب آپ لاگ اِن کر سکتے ہیں۔", "A new code has been sent.": "نیا کوڈ بھیج دیا گیا ہے۔",
    "Your job has been published successfully.": "آپ کا کام کامیابی سے شائع ہو گیا۔", "Your application has been submitted.": "آپ کی درخواست جمع ہو گئی۔", "You have already applied for this job.": "آپ پہلے ہی اس کام کے لیے درخواست دے چکے ہیں۔",
    "This job is no longer available.": "یہ کام اب دستیاب نہیں۔", "Check-in recorded.": "حاضری درج ہو گئی۔", "Hours submitted for employer verification.": "اوقات آجر کی تصدیق کے لیے بھیج دیے گئے۔",
    "Attendance verified.": "حاضری کی تصدیق ہو گئی۔", "Your response has been recorded.": "آپ کا جواب درج ہو گیا۔", "Dispute submitted for review.": "تنازعہ جائزے کے لیے جمع ہو گیا۔", "Dispute updated.": "تنازعہ اپ ڈیٹ ہو گیا۔",
    "Payment record saved. This records payment; it does not transfer money.": "ادائیگی کا ریکارڈ محفوظ ہو گیا۔ یہ صرف ریکارڈ ہے، رقم منتقل نہیں ہوتی۔",
    "Enter your full name (2 to 100 characters).": "اپنا پورا نام لکھیں (2 سے 100 حروف)۔", "Enter a valid email address.": "درست ای میل ایڈریس لکھیں۔",
    "Enter a valid 13-digit CNIC, for example 35202-1234567-1.": "درست 13 ہندسوں کا شناختی کارڈ نمبر لکھیں، مثلاً 35202-1234567-1۔",
    "Enter a valid Pakistani mobile number, for example 0300-1234567.": "درست پاکستانی موبائل نمبر لکھیں، مثلاً 0300-1234567۔",
    "This email is already registered.": "یہ ای میل پہلے سے رجسٹر ہے۔", "An account with this CNIC already exists.": "اس شناختی کارڈ سے اکاؤنٹ پہلے سے موجود ہے۔",
    "An account with this phone number already exists.": "اس فون نمبر سے اکاؤنٹ پہلے سے موجود ہے۔", "Please select your skill.": "اپنا ہنر منتخب کریں۔",
    "Please detect your location or choose it on the map.": "اپنا مقام معلوم کریں یا نقشے پر منتخب کریں۔", "Please select Labor, Admin or Employee.": "کاریگر، ایڈمن یا آجر منتخب کریں۔",
    "The Admin authorization code is incorrect.": "ایڈمن اجازت کوڈ درست نہیں۔", "Your session expired. Please try again.": "آپ کا سیشن ختم ہو گیا۔ دوبارہ کوشش کریں۔",
    "You do not have permission to do this.": "آپ کو اس کی اجازت نہیں۔",
    # ---- 3D homepage ---------------------------------------------------------
    "AI-Based Daily Wage Labor Management System": "مصنوعی ذہانت پر مبنی دہاڑی مزدوری کے انتظام کا نظام",
    "Connect · Hire · Work": "جڑیں · رکھیں · کام کریں", "Smarter Together": "مل کر زیادہ سمجھداری سے", "Empowering Pakistan's Workforce with Technology": "ٹیکنالوجی سے پاکستان کی افرادی قوت کو مضبوط بنانا",
    "Start the Tour": "سیر شروع کریں", "Scroll to walk through the office": "دفتر کی سیر کے لیے نیچے سکرول کریں", "Drag to look around · Scroll to walk": "گھمانے کے لیے ڈریگ کریں · چلنے کے لیے سکرول کریں",
    "Loading the DehadiQ office…": "دہاڑی کیو کا دفتر لوڈ ہو رہا ہے…", "Registered workers": "رجسٹرڈ کاریگر", "Live": "لائیو", "Registered Workers": "رجسٹرڈ کاریگر",
    "Reception": "استقبالیہ", "Welcome to DehadiQ": "دہاڑی کیو میں خوش آمدید", "Employer Department": "آجر کا شعبہ", "Worker Department": "کاریگر کا شعبہ", "Job Management Department": "کاموں کے انتظام کا شعبہ",
    "Attendance Department": "حاضری کا شعبہ", "Payment Department": "ادائیگی کا شعبہ", "Insights Department": "اعداد و شمار کا شعبہ",
    "Employers Dashboard": "آجر ڈیش بورڈ", "Workers Dashboard": "کاریگر ڈیش بورڈ", "Job Posting & Matching": "کام کی اشاعت اور ملاپ", "Attendance Management": "حاضری کا انتظام",
    "Payments & Records": "ادائیگیاں اور ریکارڈ", "Insights & Analytics": "اعداد و شمار اور تجزیہ", "Our Services": "ہماری خدمات",
    "Find Workers ": "کاریگر تلاش کریں", "Post Jobs": "کام شائع کریں", "Track Attendance": "حاضری دیکھیں", "Manage Payments": "ادائیگیاں سنبھالیں", "Get Insights": "اعداد و شمار دیکھیں",
    "Total workers": "کل کاریگر", "Total employers": "کل آجر", "Active jobs": "فعال کام", "Completed projects": "مکمل منصوبے", "Open jobs": "کھلے کام",
    "Average daily wage": "اوسط روزانہ اجرت", "Lowest daily wage": "کم از کم روزانہ اجرت", "Highest daily wage": "زیادہ سے زیادہ روزانہ اجرت", "Jobs by category": "زمرے کے لحاظ سے کام", "Workers by skill": "ہنر کے لحاظ سے کاریگر",
    "Worker performance": "کاریگروں کی کارکردگی", "Verified work hours": "تصدیق شدہ کام کے گھنٹے", "Verified attendance records": "تصدیق شدہ حاضری ریکارڈ", "Average hours per record": "فی ریکارڈ اوسط گھنٹے",
    "Top workers by verified hours": "تصدیق شدہ گھنٹوں کے لحاظ سے نمایاں کاریگر", "Wage statistics": "اجرت کے اعداد و شمار", "Charts and visual reports": "چارٹ اور بصری رپورٹس",
    "My jobs": "میرے کام", "My posted jobs": "میرے شائع کردہ کام", "Pending applications": "زیرِ التوا درخواستیں", "All applications": "تمام درخواستیں", "Available workers": "دستیاب کاریگر",
    "View applications": "درخواستیں دیکھیں", "Manage posted jobs": "شائع شدہ کام سنبھالیں", "Employer dashboard": "آجر ڈیش بورڈ", "Worker dashboard": "کاریگر ڈیش بورڈ",
    "Worker registration": "کاریگر رجسٹریشن", "Worker profile": "کاریگر پروفائل", "Skills and availability": "ہنر اور دستیابی", "Find available jobs": "دستیاب کام تلاش کریں", "Apply for jobs": "کام کے لیے درخواست دیں",
    "Matching jobs for your skill": "آپ کے ہنر کے مطابق کام", "My applications": "میری درخواستیں", "Job categories": "کام کے زمرے", "Latest open jobs": "تازہ ترین کھلے کام", "Worker matching": "کاریگر کا ملاپ",
    "Job status": "کام کی حالت", "Application management": "درخواستوں کا انتظام", "Check-in and check-out": "حاضری اور چھٹی", "Working hours": "کام کے اوقات", "Attendance history": "حاضری کی تاریخ",
    "Overtime information": "اوور ٹائم کی معلومات", "Regular hours": "عام گھنٹے", "Overtime hours": "اوور ٹائم گھنٹے", "Daily wage information": "روزانہ اجرت کی معلومات", "Overtime calculation": "اوور ٹائم کا حساب",
    "Payment status": "ادائیگی کی حالت", "Total paid": "کل ادا شدہ", "Awaiting payment": "ادائیگی کے منتظر", "Employer payment management": "آجر کی ادائیگیوں کا انتظام",
    "Please log in to see your own data.": "اپنا ڈیٹا دیکھنے کے لیے لاگ اِن کریں۔", "This area is for employer accounts.": "یہ حصہ آجر اکاؤنٹس کے لیے ہے۔", "This area is for worker accounts.": "یہ حصہ کاریگر اکاؤنٹس کے لیے ہے۔",
    "Nothing to show yet.": "ابھی دکھانے کے لیے کچھ نہیں۔", "Could not load data. Try again.": "ڈیٹا لوڈ نہیں ہو سکا۔ دوبارہ کوشش کریں۔", "Open full page": "مکمل صفحہ کھولیں", "Open": "کھولیں",
    "Hide panel": "پینل چھپائیں", "Show panel": "پینل دکھائیں", "Scroll progress": "سکرول کی پیش رفت", "Switch to the classic site": "سادہ ویب سائٹ پر جائیں", "Classic site": "سادہ ویب سائٹ",
    "Your browser cannot show the 3D office, so here are the departments.": "آپ کا براؤزر 3D دفتر نہیں دکھا سکتا، اس لیے شعبے یہاں دیے گئے ہیں۔", "Demo data": "آزمائشی ڈیٹا", "Welcome": "خوش آمدید",
    "Hours": "گھنٹے", "hrs": "گھنٹے", "jobs": "کام", "workers": "کاریگر", "worker(s)": "کاریگر", "Check-in:": "حاضری:", "Check-out:": "چھٹی:", "Regular:": "عام:", "Overtime:": "اوور ٹائم:",
    "Status:": "حالت:", "Raised by:": "درج کرنے والا:", "Resolution:": "حل:", "Case #": "کیس #", "available jobs": "دستیاب کام", "registered profiles": "رجسٹرڈ پروفائلز", "years experience": "سال کا تجربہ",
    "Dashboard ": "ڈیش بورڈ", "Role": "کردار", "Name": "نام", "Skill:": "ہنر:",
}

# Phrases that may sit inside a longer text node that also holds numbers/names.
# Applied only when the whole node has no exact match; longest first.
FRAGMENTS = sorted(
    [k for k in ("Check-in:", "Check-out:", "Regular:", "Overtime:", "Status:", "Raised by:", "Resolution:",
                 "Case #", "available jobs", "registered profiles", "years experience", "year(s)", "worker(s)",
                 "hrs", "Welcome,", "Demo mode - your verification code is",
                 "(it is also printed in the server terminal).")],
    key=len, reverse=True)
UR.update({
    "Demo mode - your verification code is": "آزمائشی موڈ - آپ کا تصدیقی کوڈ ہے",
    "(it is also printed in the server terminal).": "(یہ سرور ٹرمینل میں بھی چھپا ہے)۔",
})

# Labels drawn by JavaScript on the 3D page (key = English text used in the JS).
JS_KEYS = [k for k in UR if k in {
    "Total workers", "Total employers", "Active jobs", "Completed projects", "Open jobs", "Average daily wage",
    "Lowest daily wage", "Highest daily wage", "Jobs by category", "Workers by skill", "Worker performance",
    "Verified work hours", "Verified attendance records", "Average hours per record", "Top workers by verified hours",
    "My jobs", "My posted jobs", "Pending applications", "All applications", "Available workers", "Matching jobs for your skill",
    "My applications", "Latest open jobs", "Regular hours", "Overtime hours", "Total paid", "Awaiting payment",
    "Please log in to see your own data.", "This area is for employer accounts.", "This area is for worker accounts.",
    "Nothing to show yet.", "Could not load data. Try again.", "Open full page", "Hide panel", "Show panel", "Hours",
    "pending", "accepted", "rejected", "recorded", "paid", "open", "closed", "completed", "checked_in", "submitted",
    "verified", "withdrawn", "available", "unavailable", "Login", "Register", "Dashboard", "Skill:", "Wage statistics",
    "Payment records", "Attendance history", "Job status", "Worker profile", "Registered workers", "Welcome",
    "Employer dashboard", "Worker dashboard", "Registered Workers", "Application management"}]

_TEXT_NODE = re.compile(r"(?is)(<(script|style|textarea)\b.*?</\2>)|>([^<>]+)(?=<)")
_ATTR = re.compile(r'(?i)\b(placeholder|title|aria-label|alt)="([^"]*)"')


def _norm(text):
    return " ".join(_html.unescape(text).split())


def translate_text(text):
    """Urdu for one piece of text, or None if we have no translation."""
    n = _norm(text)
    if not n:
        return None
    if n in UR:
        return UR[n]
    if n.endswith(" | DehadiQ"):                     # <title> of every page
        head = n[:-len(" | DehadiQ")]
        return (UR.get(head, head) + " | " + UR["DehadiQ"]) if head in UR else None
    out, hit = n, False
    for frag in FRAGMENTS:
        if frag in out:
            out, hit = out.replace(frag, UR[frag]), True
    return out if hit else None


def translate_html(markup):
    """Translate visible text and common attributes of a rendered HTML page to Urdu."""
    def node(m):
        if m.group(1):                                # script/style/textarea: untouched
            return m.group(0)
        raw = m.group(3)
        ur = translate_text(raw)
        if ur is None:
            return m.group(0)
        lead = raw[:len(raw) - len(raw.lstrip())]
        trail = raw[len(raw.rstrip()):]
        return ">" + lead + _html.escape(ur, quote=False) + trail

    def attr(m):
        ur = translate_text(m.group(2))
        return m.group(0) if ur is None else f'{m.group(1)}="{_html.escape(ur)}"'

    return _ATTR.sub(attr, _TEXT_NODE.sub(node, markup))


def js_strings(lang):
    """Dictionary handed to the 3D page's JavaScript (empty for English)."""
    return {k: UR[k] for k in JS_KEYS} if lang == "ur" else {}
