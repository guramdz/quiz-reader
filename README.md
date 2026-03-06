# Quiz Reader 🎯

ქვიზის ავტომატური ამოხსნის პროგრამა — სკრინშოტი → OCR → GPT → ხმოვანი პასუხი.

## დაყენება

### 1. რეპოს ჩამოტვირთვა
```bash
git clone https://github.com/შენი-იუზერი/quiz-reader.git
cd quiz-reader
```

### 2. პაკეტების დაყენება
```bash
pip install -r requirements.txt
```

### 3. Tesseract OCR დაყენება
- **Windows:** https://github.com/UB-Mannheim/tesseract/wiki
- **macOS:** `brew install tesseract`
- **Linux:** `sudo apt install tesseract-ocr`

### 4. API Key-ის კონფიგურაცია
```bash
# დააკოპირე .env.example ფაილი
cp .env.example .env

# გახსენი .env და ჩაწერე შენი OpenAI key
OPENAI_API_KEY=sk-შენი-რეალური-key
```

> ⚠️ **მნიშვნელოვანი:** `.env` ფაილი არასოდეს ატვირთო GitHub-ზე!

### 5. გაშვება
```bash
python quiz_reader.py
```

## ჰოტქეი-ები

| კომბინაცია | ფუნქცია |
|---|---|
| `Ctrl+Shift+Q` | ერთჯერადი ანალიზი |
| `Ctrl+Shift+S` | ავტო-რეჟიმი (ყოველ 20 წამში) |
| `Ctrl+Shift+M` | მრავალი სწორი პასუხის რეჟიმი |
| `Ctrl+Shift+X` | გამოსვლა |
