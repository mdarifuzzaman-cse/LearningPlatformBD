#!/usr/bin/env bash
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt

# Fetch official free NCTB HSC ICT 2026-2027 PDFs (Bangla & English Versions) if not present
mkdir -p media/books/en
if [ ! -f media/books/HSC_ICT_11_12_Full_Book_2026_2027.pdf ]; then
  curl -L --fail --retry 3 -o media/books/HSC_ICT_11_12_Full_Book_2026_2027.pdf \
    "https://drive.egovcloud.gov.bd/index.php/s/ZsvSVxyvPlKjwTS/download" || true
fi
if [ ! -f media/books/en/NCTB_HSC_ICT_English_Version_2026_2027.pdf ]; then
  curl -L --fail --retry 3 -o media/books/en/NCTB_HSC_ICT_English_Version_2026_2027.pdf \
    "https://drive.egovcloud.gov.bd/index.php/s/Wrvq9ySoMHCFz1Q/download" || true
fi

python manage.py collectstatic --noinput
python manage.py split_chapter_pdfs
python manage.py migrate --noinput
python manage.py seed_hsc_ict
