<br>DigiShield_Locker_System
</br>
A comprehensive Flask-based web application for managing, extracting, and sharing personal documents with AI-powered text extraction capabilities.

Features
🔐 User Authentication
Secure user registration and login system

Password hashing for security

Session management with Flask-Session

Admin panel for user management

📄 Document Management
Support for 100+ document types including:

Government IDs (Aadhar, PAN, Voter ID, Passport)

Educational documents (Marksheets, Degree Certificates)

Employment documents (Offer Letters, Salary Slips)

Financial documents (Bank Statements, Tax Returns)

Medical records (Reports, Prescriptions)

Property and vehicle documents

Upload PDF and image files (PNG, JPG, JPEG, GIF)

Automatic text extraction using Google Gemini AI

Structured data parsing for different document types

🤖 AI-Powered Processing
Text extraction from both text-based and image-based PDFs

Intelligent field recognition for different document types

Structured data organization into key-value pairs

Support for multiple languages and formats

🔗 Sharing & Collaboration
Secure document sharing via generated links

Access control with approval system

Expiring share links (configurable duration)

Download permission management

Notification system for share requests

📱 User Interface
Responsive web design

Document preview functionality

Real-time notifications

User profile management

Admin dashboard for user management

Installation
Prerequisites
Python 3.8+

Google Gemini API key

SQLite database

Setup Steps
Clone the repository

bash
git clone <your-repo-url>
cd document-management-system
Create virtual environment

bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
Install dependencies

bash
pip install -r requirements.txt
Configure environment

Update GEMINI_API_KEY in the code with your Google Gemini API key

Modify SECRET_KEY for production use

Initialize database

bash
python
>>> from app import db, app
>>> with app.app_context():
...     db.create_all()
Run the application

bash
python app.py
Access the application

Open browser and go to http://localhost:5000

Register a new account or use admin credentials:

Email: admin@gmail.com

Password: admin123

API Endpoints
Authentication
POST /login - User login

POST /register - User registration

GET /logout - User logout

POST /admin_login - Admin login

Document Management
POST /upload - Upload document

GET /delete/<document_name> - Delete document

GET /preview/<document_name> - Preview extracted data

GET /api/documents - Get all user documents

GET /api/documents/<document_name> - Get specific document

Sharing & Notifications
POST /api/share - Create share link

GET /shared/<token> - Access shared documents

GET /api/notifications - Get user notifications

POST /api/notifications/read - Mark notifications as read

POST /api/share/approve - Approve share request

Document Types Supported
The system supports over 100 document types organized into categories:

Government IDs: Aadhar Card, PAN Card, Voter ID, Passport, etc.

Educational Documents: Marksheets (Class 1-12, SEM 1-8), Degree Certificates

Employment Documents: Offer Letters, Appointment Letters, Salary Slips

Financial Documents: Bank Statements, Loan Documents, Tax Returns

Medical Records: Reports, Test Results, Prescriptions, Insurance

Property Documents: Rental Agreements, Utility Bills, Property Papers

Vehicle Documents: RC Book, Insurance, PUC Certificate

Miscellaneous: Photographs, Legal Documents, Certificates

Technology Stack
Backend: Flask, SQLAlchemy

Database: SQLite

AI/ML: Google Gemini API for text extraction

File Processing: pdf2image, PyPDF2

Authentication: Werkzeug security

Session Management: Flask-Session

Frontend: Jinja2 templates, HTML, CSS, JavaScript

Security Features
Password hashing with salt

Session-based authentication

Secure file upload validation

File type restrictions

Size limitations on uploads

Secure document sharing with tokens

Admin access control

File Structure
text
├── app.py                 # Main application file
├── templates/            # HTML templates
├── user_uploads/         # User uploaded files
├── extracted_data/       # Extracted text data
├── temp/                # Temporary processing files
└── flask_session/       # Session storage
Configuration
Key configuration options in app.py:

SECRET_KEY: Application secret key

UPLOAD_FOLDER: Directory for user uploads

MAX_CONTENT_LENGTH: Maximum file size (16MB)

GEMINI_API_KEY: Google Gemini API key

SESSION_LIFETIME: Session expiration (7 days)

Contributing
Fork the repository

Create a feature branch

Make your changes

Add tests if applicable

Submit a pull request

License
This project is licensed under the MIT License - see the LICENSE file for details.

Support
For support or questions, please open an issue in the GitHub repository or contact the development team.

Future Enhancements
Multi-language support

Advanced search functionality

Document categorization

Bulk operations

Mobile application

Cloud storage integration

Advanced AI processing

Document expiration alerts

Two-factor authentication
