# Digital Locker System

A secure document management system built with Flask that allows users to store, manage and share their important documents.

## Features

- User Authentication
- Document Upload & Management
- OCR Text Extraction
- Document Sharing
- Admin Panel
- Secure Storage

## Installation

1. Clone the repository:
```bash
git clone https://github.com/yourusername/digilocker.git
cd digilocker
```

2. Create virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows
```

3. Install requirements:
```bash
pip install -r requirements.txt
```

4. Set up environment variables:
```bash
cp .env.example .env
# Edit .env with your settings
```

5. Initialize database:
```bash
flask db upgrade
```

6. Run the application:
```bash
python run.py
```

## Usage

- Register new account or login
- Upload documents
- Extract text from documents
- Share documents with others
- Admin login: admin@gmail.com / admin123

## License

MIT License