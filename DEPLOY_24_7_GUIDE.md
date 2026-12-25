# ২৪/৭ লাইভ হোস্টিং গাইড — কম্পিউটার বন্ধ থাকলেও ওয়েবসাইট চালু থাকবে (Render.com Free Cloud)

আপনার পিসি বন্ধ থাকলেও বিশ্বের যেকোনো জায়গা থেকে যেকোনো মোবাইল/কম্পিউটারে **২৪/৭** ওয়েবসাইটটি চালু রাখতে **Render.com** (সম্পূর্ণ ফ্রি PostgreSQL সহ) ব্যবহার করুন। এই প্রোজেক্টে `render.yaml`, `build.sh`, `Procfile` এবং অটো-সিডার আগেই প্রস্তুত করে দেওয়া হয়েছে!

## মাত্র ৫ মিনিটে স্থায়ী ওয়েব অ্যাড্রেস (`https://learning-platform-bd.onrender.com`) তৈরির ধাপসমূহ

### ধাপ ১: GitHub-এ প্রোজেক্ট আপলোড করুন
1. https://github.com -এ ফ্রি অ্যাকাউন্ট খুলুন (বা লগইন করুন) এবং `LearningPlatformBD` নামে একটি নতুন রিপোজিটরি তৈরি করুন।
2. প্রোজেক্ট ফোল্ডারে (`e:\Projects\LearningPlatformBD`) টার্মিনাল খুলে নিচের কমান্ডগুলো চালান:
```powershell
git init
git add .
git commit -m "Initial 24/7 Cloud Deploy — LearningPlatformBD HSC ICT"
git branch -M main
git remote add origin https://github.com/আপনার-ইউজারনেম/LearningPlatformBD.git
git push -u origin main
```

### ধাপ ২: Render.com-এ ১-ক্লিক ডিপ্লয় (Blueprint)
1. https://render.com -এ যান এবং **Sign in with GitHub** দিয়ে ফ্রি অ্যাকাউন্টে লগইন করুন।
2. ড্যাশবোর্ডের ওপরে **New + → Blueprint** ক্লিক করুন।
3. আপনার `LearningPlatformBD` GitHub রিপোজিটরিটি সিলেক্ট করে **Apply** বাটনে ক্লিক করুন।
4. Render স্বয়ংক্রিয়ভাবে `render.yaml` পড়ে:
   - ফ্রি **PostgreSQL ডেটাবেজ** তৈরি করবে,
   - `build.sh` চালিয়ে ৬টি অধ্যায়ের PDF ভাগ করবে, মাইগ্রেশন করবে, ৬টি অধ্যায় কোর্স (পেইড কোর্স ৳২০), ১১৬টি ইউনিক ভিডিও ও ১২০টি MCQ স্বয়ংক্রিয়ভাবে যুক্ত করবে,
   - এবং আপনাকে একটি স্থায়ী ২৪/৭ ওয়েব অ্যাড্রেস দেবে: **`https://learning-platform-bd.onrender.com`**!

### ধাপ ৩: ক্লাউড অ্যাডমিন লগইন তথ্য
- **Admin Username:** `mdarifuzzaman-cse`
- **Initial Password:** `Admin@2026LPBD` *(ডিপ্লয় হয়ে গেলে Render Environment Variables বা প্রোফাইল থেকে পাসওয়ার্ড পরিবর্তন করে নেবেন)*
- **bKash (Personal):** `01746-974946`
- **Nagad (Personal):** `01939-931139`
