import os
import mimetypes
import uuid
import re
import json
import warnings
from datetime import datetime, timedelta
from pathlib import Path
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask, render_template, request, redirect, url_for, send_from_directory, flash, jsonify, session
from flask_session import Session
from flask_sqlalchemy import SQLAlchemy
from pdf2image import convert_from_bytes
import PyPDF2
import google.generativeai as genai
from base64 import b64encode, b64decode

# Initialize Flask app
app = Flask(__name__)

# Add this new code after app initialization
def timeago(date):
    """Convert datetime to relative time string"""
    now = datetime.utcnow()
    diff = now - date
    
    seconds = diff.total_seconds()
    if seconds < 60:
        return 'just now'
    elif seconds < 3600:
        minutes = int(seconds / 60)
        return f'{minutes} minute{"s" if minutes != 1 else ""} ago'
    elif seconds < 86400:
        hours = int(seconds / 3600)
        return f'{hours} hour{"s" if hours != 1 else ""} ago'
    elif seconds < 604800:
        days = int(seconds / 86400)
        return f'{days} day{"s" if days != 1 else ""} ago'
    elif seconds < 2592000:
        weeks = int(seconds / 604800)
        return f'{weeks} week{"s" if weeks != 1 else ""} ago'
    else:
        return date.strftime('%Y-%m-%d %H:%M')

# Register the filter with Jinja2
app.jinja_env.filters['timeago'] = timeago

# Suppress warnings
warnings.filterwarnings('ignore')

# Configuration
app.config['SECRET_KEY'] = 'your-secret-key-here'  # Change this to a random secret key
app.config['SESSION_TYPE'] = 'filesystem'
app.config['SESSION_FILE_DIR'] = './flask_session'  # Directory for session files
app.config['SESSION_PERMANENT'] = True  # Sessions persist across server restarts
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)  # Session expiration
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'user_uploads'
app.config['ALLOWED_EXTENSIONS'] = {'pdf', 'png', 'jpg', 'jpeg', 'gif'}
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max
app.config['EXTRACTED_DATA_FOLDER'] = 'extracted_data'
app.config['TEMP_FOLDER'] = 'temp'

# Configure Gemini API
GEMINI_API_KEY = "YOUR_API_KEY"
genai.configure(api_key=GEMINI_API_KEY)

# Initialize the Gemini model
model = genai.GenerativeModel('gemini-1.5-flash')

# Initialize extensions
Session(app)
db = SQLAlchemy(app)

# Create necessary directories
os.makedirs(app.config['EXTRACTED_DATA_FOLDER'], exist_ok=True)
os.makedirs(app.config['TEMP_FOLDER'], exist_ok=True)
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# User Model
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# Add new model for shared documents
class SharedDocuments(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    share_token = db.Column(db.String(200), unique=True, nullable=False)
    documents = db.Column(db.Text, nullable=False)  # JSON string of document names
    allow_download = db.Column(db.Boolean, default=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# Add new models
class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    type = db.Column(db.String(50), nullable=False)
    message = db.Column(db.String(500), nullable=False)
    read = db.Column(db.Boolean, default=False)
    request_id = db.Column(db.String(100), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class ShareRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    requester_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    documents = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, approved, denied
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# Predefined documents with their expected fields
DOCUMENTS = {
    # Existing documents
    "Aadhar Card": ["name", "aadhar_number", "dob", "gender", "address", "language"],
    "PAN Card": ["name", "pan_number", "dob", "father_name"],
    "Birth Certificate": ["name", "dob", "place_of_birth", "father_name", "mother_name"],
    "Voter ID": ["name", "voter_id", "dob", "address"],
    "Driving License": ["name", "license_number", "dob", "address", "validity"],
    "Marksheet": ["name", "roll_number", "institution", "year", "grades"],
    
    # New documents
    "Passport": ["name", "passport_number", "nationality", "dob", "place_of_birth", "issue_date", "expiry_date"],
    "Ration Card": ["name", "ration_card_number", "family_members", "address"],
    "Marriage Certificate": ["husband_name", "wife_name", "marriage_date", "place_of_marriage"],
    "NPR ID": ["name", "npr_number", "dob", "address"],
    
    # School Marksheets
    "Class 1 Marksheet": ["name", "school", "year", "grades", "roll_number"],
    "Class 2 Marksheet": ["name", "school", "year", "grades", "roll_number"],
    "Class 3 Marksheet": ["name", "school", "year", "grades", "roll_number"],
    "Class 4 Marksheet": ["name", "school", "year", "grades", "roll_number"],
    "Class 5 Marksheet": ["name", "school", "year", "grades", "roll_number"],
    "Class 6 Marksheet": ["name", "school", "year", "grades", "roll_number"],
    "Class 7 Marksheet": ["name", "school", "year", "grades", "roll_number"],
    "Class 8 Marksheet": ["name", "school", "year", "grades", "roll_number"],
    "Class 9 Marksheet": ["name", "school", "year", "grades", "roll_number"],
    "Class 10 Marksheet": ["name", "school", "year", "grades", "roll_number"],
    "Class 12 Marksheet": ["name", "school", "year", "grades", "roll_number"],
    
    # College Marksheets
    "SEM-1 Marksheet": ["name", "college", "university", "year", "grades", "enrollment_number"],
    "SEM-2 Marksheet": ["name", "college", "university", "year", "grades", "enrollment_number"],
    "SEM-3 Marksheet": ["name", "college", "university", "year", "grades", "enrollment_number"],
    "SEM-4 Marksheet": ["name", "college", "university", "year", "grades", "enrollment_number"],
    "SEM-5 Marksheet": ["name", "college", "university", "year", "grades", "enrollment_number"],
    "SEM-6 Marksheet": ["name", "college", "university", "year", "grades", "enrollment_number"],
    "SEM-7 Marksheet": ["name", "college", "university", "year", "grades", "enrollment_number"],
    "SEM-8 Marksheet": ["name", "college", "university", "year", "grades", "enrollment_number"],
    
    # Degree Certificates
    "Bachelor's Degree Certificate": ["name", "degree", "college", "university", "year", "enrollment_number"],
    "Master's Degree Certificate": ["name", "degree", "college", "university", "year", "enrollment_number"],
    "Diplomas & Certifications": ["name", "certificate_name", "issuing_organization", "issue_date", "validity"],
    
    # Exam Results
    "Gujcate Result": ["name", "roll_number", "year", "marks", "percentage"],
    "JEE Result": ["name", "roll_number", "year", "marks", "percentile"],
    "JEE Advance Result": ["name", "roll_number", "year", "marks", "rank"],
    
    # School/College Certificates
    "Migration Certificate": ["name", "from_institution", "to_institution", "year"],
    "Transfer Certificate (TC)": ["name", "school", "year", "reason_for_leaving"],
    "Bonafide Certificate": ["name", "institution", "purpose", "validity_period"],
    "Character Certificate": ["name", "institution", "year", "conduct"],
    
    # Employment Documents
    "Offer Letters": ["name", "company", "position", "joining_date", "salary"],
    "Appointment Letters": ["name", "company", "position", "joining_date", "employee_id"],
    "Experience Letters": ["name", "company", "position", "duration", "last_salary"],
    "Salary Slips": ["name", "company", "month_year", "basic_salary", "deductions", "net_salary"],
    "Employment Contracts": ["name", "company", "position", "start_date", "end_date", "terms"],
    "Resignation Letter": ["name", "company", "position", "last_working_date", "reason"],
    "Joining Letter": ["name", "company", "position", "joining_date", "reporting_to"],
    "Employee ID Card Scan": ["name", "company", "employee_id", "designation", "validity"],
    
    # Property Documents
    "Rental Agreement": ["landlord_name", "tenant_name", "property_address", "rent_amount", "duration"],
    "Electricity Bill": ["consumer_name", "consumer_number", "address", "bill_amount", "due_date"],
    "Water Bill": ["consumer_name", "consumer_number", "address", "bill_amount", "due_date"],
    "Gas Connection Bill": ["consumer_name", "consumer_number", "address", "bill_amount", "due_date"],
    "Property Tax Receipt": ["owner_name", "property_address", "tax_amount", "payment_date"],
    "Property Registration Papers": ["buyer_name", "seller_name", "property_address", "registration_date", "value"],
    "House Loan Agreement": ["borrower_name", "lender_name", "loan_amount", "interest_rate", "tenure"],
    "Home Insurance": ["policy_holder", "insurance_company", "policy_number", "sum_insured", "premium"],
    "Society NOC": ["applicant_name", "society_name", "purpose", "validity"],
    
    # Bank Documents
    "Bank Statements": ["account_holder", "account_number", "bank_name", "period", "transactions"],
    "Cancelled Cheque": ["account_holder", "account_number", "bank_name", "branch"],
    "Passbook Copy": ["account_holder", "account_number", "bank_name", "balance"],
    "Cheque Book Request Receipt": ["account_holder", "account_number", "bank_name", "request_date"],
    "Loan Documents": ["borrower_name", "loan_type", "loan_amount", "interest_rate", "tenure"],
    "Personal Loan": ["borrower_name", "lender_name", "loan_amount", "interest_rate", "tenure"],
    "Home Loan": ["borrower_name", "lender_name", "loan_amount", "interest_rate", "tenure"],
    "Car Loan": ["borrower_name", "lender_name", "loan_amount", "interest_rate", "tenure"],
    "Education Loan": ["borrower_name", "lender_name", "loan_amount", "interest_rate", "tenure"],
    "EMI Statements": ["borrower_name", "loan_type", "emi_amount", "due_date", "outstanding"],
    "Credit Card Statements": ["card_holder", "card_number", "bank_name", "due_amount", "due_date"],
    "Fixed Deposit Receipts": ["depositor_name", "deposit_number", "amount", "interest_rate", "maturity_date"],
    
    # Tax Documents
    "Income Tax Returns": ["taxpayer_name", "pan_number", "assessment_year", "income", "tax_paid"],
    "TDS Certificates": ["taxpayer_name", "pan_number", "employer_name", "tds_amount", "financial_year"],
    "GST Registration Certificate": ["business_name", "gst_number", "registration_date", "business_type"],
    "GST Returns": ["business_name", "gst_number", "period", "tax_amount", "filing_date"],
    "Advance Tax Payment Receipt": ["taxpayer_name", "pan_number", "payment_amount", "payment_date"],
    "Tax Payment Challans": ["taxpayer_name", "pan_number", "payment_amount", "payment_date", "assessment_year"],
    
    # Medical Documents
    "Medical Report": ["patient_name", "doctor_name", "hospital_name", "diagnosis", "date"],
    "Blood Test": ["patient_name", "test_name", "result", "date", "lab_name"],
    "MRI": ["patient_name", "body_part", "date", "radiologist_name", "findings"],
    "CT Scan": ["patient_name", "body_part", "date", "radiologist_name", "findings"],
    "X-ray": ["patient_name", "body_part", "date", "radiologist_name", "findings"],
    "Doctor Prescriptions": ["patient_name", "doctor_name", "date", "medicines", "diagnosis"],
    "Hospital Bills": ["patient_name", "hospital_name", "bill_amount", "date", "services"],
    "Health Insurance Policy": ["policy_holder", "insurance_company", "policy_number", "sum_insured", "premium"],
    "Mediclaim Card": ["card_holder", "insurance_company", "policy_number", "validity"],
    "Discharge Summary": ["patient_name", "hospital_name", "admission_date", "discharge_date", "diagnosis"],
    "Vaccination Certificates": ["recipient_name", "vaccine_name", "date", "batch_number", "administered_by"],
    "COVID Certificate": ["recipient_name", "vaccine_name", "dose_number", "date", "administered_by"],
    "Polio, Hepatitis, etc.": ["recipient_name", "vaccine_name", "date", "batch_number", "administered_by"],
    
    # Vehicle Documents
    "Registration (RC Book)": ["owner_name", "vehicle_number", "chassis_number", "engine_number", "registration_date"],
    "Driving License": ["name", "license_number", "dob", "address", "validity"],
    "Pollution Under Control (PUC)": ["vehicle_number", "owner_name", "test_date", "expiry_date", "emission_levels"],
    "Vehicle Insurance": ["policy_holder", "insurance_company", "policy_number", "vehicle_number", "validity"],
    "Road Tax Payment Receipt": ["owner_name", "vehicle_number", "tax_amount", "payment_date", "validity"],
    "Vehicle Purchase Invoice": ["buyer_name", "seller_name", "vehicle_details", "purchase_date", "amount"],
    "Vehicle Fitness Certificate": ["owner_name", "vehicle_number", "test_date", "expiry_date", "fitness_status"],
    
    # Miscellaneous Documents
    "Passport-size Photographs": ["person_name", "date_taken"],
    "Power of Attorney": ["grantor_name", "attorney_name", "purpose", "execution_date"],
    "Will Document": ["testator_name", "execution_date", "witnesses"],
    "NOC": ["applicant_name", "issuing_authority", "purpose", "validity"],
    "PMAY card": ["beneficiary_name", "card_number", "issue_date", "scheme_details"],
    "PM-Kisan": ["beneficiary_name", "registration_number", "installment_details"],
    "Courier Receipts": ["sender_name", "receiver_name", "tracking_number", "date", "contents"],
    "Letters from Govt Bodies": ["recipient_name", "issuing_authority", "reference_number", "date", "subject"],
    "Custom Uploaded Files": ["description"],
    "Miscellaneous Family Documents": ["description"],
    "Any Uploaded Notes/Receipts": ["description"],
    "Uncategorized Scans": ["description"]
}

# Create database tables
with app.app_context():
    db.create_all()

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def get_user_upload_dir(user_id):
    """Get the upload directory for a specific user"""
    user_dir = os.path.join(app.config['UPLOAD_FOLDER'], str(user_id))
    if not os.path.exists(user_dir):
        os.makedirs(user_dir)
    return user_dir

def get_user_data_dir(user_id):
    """Get the extracted data directory for a specific user"""
    user_data_dir = os.path.join(app.config['EXTRACTED_DATA_FOLDER'], str(user_id))
    if not os.path.exists(user_data_dir):
        os.makedirs(user_data_dir)
    return user_data_dir

def get_uploaded_documents(user_id):
    """Get dictionary of document names to their filenames for a specific user"""
    user_dir = get_user_upload_dir(user_id)
    uploaded = {}
    
    if os.path.exists(user_dir):
        for doc_name in DOCUMENTS.keys():
            for filename in os.listdir(user_dir):
                if doc_name.lower() in filename.lower():
                    uploaded[doc_name] = filename
                    break
    return uploaded

def get_document_info(user_id, doc_name, filename):
    """Get complete information about a document"""
    user_dir = get_user_upload_dir(user_id)
    file_path = os.path.join(user_dir, filename)
    mime_type = mimetypes.guess_type(file_path)[0]
    size = os.path.getsize(file_path)
    
    return {
        "document_name": doc_name,
        "filename": filename,
        "file_size_bytes": size,
        "mime_type": mime_type,
        "download_url": url_for('uploaded_file', user_id=user_id, filename=filename, _external=True),
        "preview_url": url_for('preview_document', document_name=doc_name, _external=True),
        "upload_date": datetime.fromtimestamp(os.path.getctime(file_path)).isoformat()
    }

def extract_text_from_image(image_path):
    """Extract text from an image file using Gemini 1.5"""
    try:
        response = model.generate_content(
            ["Extract all the text from this image with high accuracy. Include all formatting, tables, and special characters.", 
             genai.upload_file(image_path)]
        )
        return response.text
    except Exception as e:
        return f"Error processing image: {str(e)}"

def extract_text_from_pdf(pdf_path):
    """Extract text from a PDF file (both text-based and image-based pages)"""
    try:
        extracted_text = ""
        
        with open(pdf_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)
            
            for page_num in range(len(reader.pages)):
                page = reader.pages[page_num]
                page_text = page.extract_text()
                
                if page_text.strip():
                    extracted_text += f"\nPage {page_num + 1}:\n{page_text}\n"
                else:
                    try:
                        images = convert_from_bytes(
                            open(pdf_path, 'rb').read(),
                            first_page=page_num+1,
                            last_page=page_num+1,
                            dpi=300
                        )
                        
                        if images:
                            temp_img_path = os.path.join(app.config['TEMP_FOLDER'], f"temp_page_{page_num}.jpg")
                            images[0].save(temp_img_path, "JPEG", quality=95)
                            
                            img_text = extract_text_from_image(temp_img_path)
                            extracted_text += f"\nPage {page_num + 1} (image):\n{img_text}\n"
                            
                            if os.path.exists(temp_img_path):
                                os.remove(temp_img_path)
                    except Exception as img_e:
                        extracted_text += f"\nPage {page_num + 1}: Could not extract text - {str(img_e)}\n"
        
        return extracted_text if extracted_text else "No text could be extracted from the PDF."
    except Exception as e:
        return f"Error processing PDF: {str(e)}"

def structure_extracted_text(raw_text, doc_type):
    """Structure the extracted text into key-value pairs based on document type"""
    structured_data = {"raw_text": raw_text}
    
    if doc_type == "Aadhar Card":
        aadhaar_no = re.search(r"\b[0-9]{4}\s[0-9]{4}\s[0-9]{4}\b", raw_text)
        if aadhaar_no:
            structured_data["aadhar_number"] = aadhaar_no.group(0)
        
        name = re.search(r"(?i)Name\s*[:]?\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)", raw_text)
        if not name:
            name = re.search(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b", raw_text)
        if name:
            structured_data["name"] = name.group(1).strip()
        
        dob = re.search(r"(?i)(?:DOB|Date of Birth)\s*[:]?\s*(\d{2}[/-]\d{2}[/-]\d{4})", raw_text)
        if dob:
            structured_data["dob"] = dob.group(1)
        
        gender = re.search(r"(?i)Gender\s*[:]?\s*([A-Za-z]+)", raw_text)
        if gender:
            structured_data["gender"] = gender.group(1).capitalize()
        
        address = re.search(r"(?i)Address\s*[:]?\s*([\w\s,.-]+)\n", raw_text)
        if address:
            structured_data["address"] = address.group(1).strip()
    
    elif doc_type == "PAN Card":
        pan_no = re.search(r"\b[A-Z]{5}[0-9]{4}[A-Z]{1}\b", raw_text)
        if pan_no:
            structured_data["pan_number"] = pan_no.group(0)
        
        name = re.search(r"(?i)Name\s*[:]?\s*([A-Z\s]+)\b", raw_text)
        if name:
            structured_data["name"] = name.group(1).strip()
        
        father_name = re.search(r"(?i)Father'?s?\s*Name\s*[:]?\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)", raw_text)
        if father_name:
            structured_data["father_name"] = father_name.group(1).strip()
        
        dob = re.search(r"(?i)Date of Birth\s*[:]?\s*(\d{2}[/-]\d{2}[/-]\d{4})", raw_text)
        if dob:
            structured_data["dob"] = dob.group(1)
    
    elif doc_type == "Driving License":
        dl_no = re.search(r"(?i)(?:DL No\.?|Licence No\.?)\s*[:]?\s*([A-Za-z0-9]+)", raw_text)
        if not dl_no:
            dl_no = re.search(r"\b[A-Za-z]{2}[0-9]{2,3}[0-9]{4}[0-9]{7}\b", raw_text)
        if dl_no:
            structured_data["license_number"] = dl_no.group(1)
        
        name = re.search(r"(?i)Name\s*[:]?\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)", raw_text)
        if name:
            structured_data["name"] = name.group(1).strip()
        
        dob = re.search(r"(?i)Date of Birth\s*[:]?\s*(\d{2}[/-]\d{2}[/-]\d{4})", raw_text)
        if dob:
            structured_data["dob"] = dob.group(1)
        
        address = re.search(r"(?i)Address\s*[:]?\s*([\w\s,.-]+)\n", raw_text)
        if address:
            structured_data["address"] = address.group(1).strip()
    
    return structured_data

def save_extracted_data(user_id, doc_name, data):
    """Save extracted data to a file in JSON format"""
    user_data_dir = get_user_data_dir(user_id)
    filename = f"{doc_name}_{uuid.uuid4().hex[:8]}.json"
    filepath = os.path.join(user_data_dir, filename)
    
    with open(filepath, 'w') as f:
        json.dump(data, f, indent=2)
    
    return filename

@app.route('/')
def index():
    if 'user_id' not in session:
        return render_template('index.html', documents=DOCUMENTS.keys(), uploaded={})
    
    user_id = session['user_id']
    uploaded = get_uploaded_documents(user_id)
    
    # Get notifications for the user
    notifications = Notification.query.filter_by(user_id=user_id).order_by(Notification.created_at.desc()).all()
    pending_notifications = Notification.query.filter_by(user_id=user_id, read=False).count()
    
    return render_template('index.html', 
                         documents=DOCUMENTS.keys(), 
                         uploaded=uploaded,
                         user_name=session.get('user_name'),
                         notifications=notifications,
                         pending_notifications=pending_notifications)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        remember = True if request.form.get('remember') else False
        
        user = User.query.filter_by(email=email).first()
        
        if not user or not check_password_hash(user.password, password):
            flash('Invalid email or password', 'error')
            return redirect(url_for('login'))
        
        session['user_id'] = user.id
        session['user_name'] = user.name
        session['user_email'] = user.email
        
        if remember:
            session.permanent = True
        
        flash('Login successful!', 'success')
        return redirect(url_for('index'))
    
    return render_template('login.html')

@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        if email == 'admin@gmail.com' and password == 'admin123':
            session['is_admin'] = True
            session['user_id'] = 0  # Special ID for admin
            flash('Admin login successful!', 'success')
            return redirect(url_for('admin_panel'))
        else:
            flash('Invalid admin credentials', 'error')
    
    return render_template('admin_login.html')

@app.route('/admin_panel')
def admin_panel():
    if not session.get('is_admin', False):
        flash('Unauthorized access', 'error')
        return redirect(url_for('login'))
        
    users = User.query.all()
    user_documents = {}
    for user in users:
        uploaded = get_uploaded_documents(user.id)
        user_documents[user.id] = list(uploaded.keys())
        # Show full password hash now
        user.password = user.password
    
    return render_template('admin_panel.html', users=users, user_documents=user_documents)

@app.route('/admin/edit_password/<int:user_id>', methods=['POST'])
def admin_edit_password(user_id):
    if not session.get('is_admin', False):
        return jsonify({"status": "error", "message": "Unauthorized"}), 401

    new_password = request.form.get('new_password')
    if not new_password:
        flash('Password cannot be empty', 'error')
        return redirect(url_for('admin_panel'))

    user = User.query.get(user_id)
    if user:
        user.password = generate_password_hash(new_password)
        db.session.commit()
        flash(f'Password updated for user {user.name}', 'success')
    else:
        flash('User not found', 'error')
    
    return redirect(url_for('admin_panel'))
    
@app.route('/admin/delete_user/<int:user_id>', methods=['POST'])
def admin_delete_user(user_id):
    if not session.get('is_admin', False):
        flash('Unauthorized access', 'error')
        return redirect(url_for('admin_panel'))
    if user_id == 0:
        flash('Cannot delete admin account.', 'error')
        return redirect(url_for('admin_panel'))
    user = User.query.get(user_id)
    if user:
        # Delete user uploads
        user_upload_dir = get_user_upload_dir(user_id)
        if os.path.exists(user_upload_dir):
            for f in os.listdir(user_upload_dir):
                try:
                    os.remove(os.path.join(user_upload_dir, f))
                except Exception:
                    pass
            try:
                os.rmdir(user_upload_dir)
            except Exception:
                pass
        # Delete extracted data
        user_data_dir = get_user_data_dir(user_id)
        if os.path.exists(user_data_dir):
            for f in os.listdir(user_data_dir):
                try:
                    os.remove(os.path.join(user_data_dir, f))
                except Exception:
                    pass
            try:
                os.rmdir(user_data_dir)
            except Exception:
                pass
        # Delete notifications and share requests
        Notification.query.filter_by(user_id=user_id).delete()
        ShareRequest.query.filter_by(owner_id=user_id).delete()
        ShareRequest.query.filter_by(requester_id=user_id).delete()
        SharedDocuments.query.filter_by(owner_id=user_id).delete()
        db.session.delete(user)
        db.session.commit()
        flash('User account deleted successfully.', 'success')
    else:
        flash('User not found.', 'error')
    return redirect(url_for('admin_panel'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        if password != confirm_password:
            flash('Passwords do not match', 'error')
            return redirect(url_for('register'))
        
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash('Email already registered', 'error')
            return redirect(url_for('register'))
        
        hashed_password = generate_password_hash(password)
        new_user = User(name=name, email=email, password=hashed_password)
        db.session.add(new_user)
        db.session.commit()
        
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('index'))


@app.route('/delete_account', methods=['POST'])
def delete_account():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user_id = session['user_id']
    user = User.query.get(user_id)
    if user:
        # Delete user uploads
        user_upload_dir = get_user_upload_dir(user_id)
        if os.path.exists(user_upload_dir):
            for f in os.listdir(user_upload_dir):
                try:
                    os.remove(os.path.join(user_upload_dir, f))
                except Exception:
                    pass
            try:
                os.rmdir(user_upload_dir)
            except Exception:
                pass
        # Delete extracted data
        user_data_dir = get_user_data_dir(user_id)
        if os.path.exists(user_data_dir):
            for f in os.listdir(user_data_dir):
                try:
                    os.remove(os.path.join(user_data_dir, f))
                except Exception:
                    pass
            try:
                os.rmdir(user_data_dir)
            except Exception:
                pass
        # Delete notifications and share requests
        Notification.query.filter_by(user_id=user_id).delete()
        ShareRequest.query.filter_by(owner_id=user_id).delete()
        ShareRequest.query.filter_by(requester_id=user_id).delete()
        SharedDocuments.query.filter_by(owner_id=user_id).delete()
        db.session.delete(user)
        db.session.commit()
        session.clear()
        flash('Your account has been deleted.', 'success')
        return redirect(url_for('index'))
    flash('Account deletion failed.', 'danger')
    return redirect(url_for('profile'))



@app.route('/profile')
def profile():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    if not user:
        session.clear()
        return redirect(url_for('login'))
    
    return render_template('profile.html', user=user)

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if 'file' not in request.files:
        flash('No file selected', 'error')
        return redirect(url_for('index'))
    
    file = request.files['file']
    document_name = request.form.get('document_name')
    user_id = session['user_id']
    
    if file.filename == '':
        flash('No file selected', 'error')
        return redirect(url_for('index'))
    
    if file and allowed_file(file.filename) and document_name in DOCUMENTS:
        user_dir = get_user_upload_dir(user_id)
        uploaded = get_uploaded_documents(user_id)
        
        if document_name in uploaded:
            try:
                os.remove(os.path.join(user_dir, uploaded[document_name]))
                user_data_dir = get_user_data_dir(user_id)
                for f in os.listdir(user_data_dir):
                    if f.startswith(document_name):
                        os.remove(os.path.join(user_data_dir, f))
            except OSError:
                pass
        
        unique_id = uuid.uuid4().hex[:8]
        ext = file.filename.rsplit('.', 1)[1].lower()
        filename = f"{document_name}_{unique_id}.{ext}"
        filepath = os.path.join(user_dir, filename)
        file.save(filepath)
        
        try:
            if ext == 'pdf':
                extracted_text = extract_text_from_pdf(filepath)
            else:
                extracted_text = extract_text_from_image(filepath)
            
            structured_data = structure_extracted_text(extracted_text, document_name)
            save_extracted_data(user_id, document_name, structured_data)
            
            flash(f'{document_name} uploaded and processed successfully!', 'success')
        except Exception as e:
            flash(f'{document_name} uploaded but OCR processing failed: {str(e)}', 'warning')
    else:
        flash('Invalid file type or document name', 'error')
    
    return redirect(url_for('index'))

@app.route('/delete/<document_name>')
def delete_file(document_name):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    if document_name in DOCUMENTS:
        user_dir = get_user_upload_dir(user_id)
        uploaded = get_uploaded_documents(user_id)
        
        if document_name in uploaded:
            try:
                os.remove(os.path.join(user_dir, uploaded[document_name]))
                user_data_dir = get_user_data_dir(user_id)
                for f in os.listdir(user_data_dir):
                    if f.startswith(document_name):
                        os.remove(os.path.join(user_data_dir, f))
                flash(f'{document_name} deleted successfully!', 'success')
            except OSError as e:
                flash(f'Error deleting {document_name}: {str(e)}', 'error')
    return redirect(url_for('index'))

@app.route('/preview/<document_name>')
def preview_document(document_name):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    if document_name not in DOCUMENTS:
        flash('Invalid document name', 'error')
        return redirect(url_for('index'))
    
    user_data_dir = get_user_data_dir(user_id)
    if not os.path.exists(user_data_dir):
        flash('No extracted data found for this document', 'error')
        return redirect(url_for('index'))
    
    extracted_files = [f for f in os.listdir(user_data_dir) 
                      if f.startswith(document_name)]
    
    if not extracted_files:
        flash('No extracted data found for this document', 'error')
        return redirect(url_for('index'))
    
    extracted_files.sort(key=lambda x: os.path.getmtime(
        os.path.join(user_data_dir, x)), reverse=True)
    latest_file = extracted_files[0]
    filepath = os.path.join(user_data_dir, latest_file)
    
    with open(filepath, 'r') as f:
        extracted_data = json.load(f)
    
    return render_template('preview.html', 
                         document_name=document_name,
                         data=extracted_data,
                         expected_fields=DOCUMENTS[document_name])

@app.route('/uploads/<user_id>/<filename>')
def uploaded_file(user_id, filename):
    if 'user_id' not in session or str(session['user_id']) != user_id:
        return redirect(url_for('login'))
    
    user_dir = get_user_upload_dir(user_id)
    return send_from_directory(user_dir, filename)

@app.route('/api/documents', methods=['GET'])
def api_get_documents():
    if 'user_id' not in session:
        return jsonify({"status": "error", "message": "Unauthorized"}), 401
    
    user_id = session['user_id']
    uploaded = get_uploaded_documents(user_id)
    documents_info = []
    
    for doc_name, filename in uploaded.items():
        documents_info.append(get_document_info(user_id, doc_name, filename))
    
    return jsonify({
        "status": "success",
        "count": len(documents_info),
        "documents": documents_info
    })

@app.route('/api/documents/<document_name>', methods=['GET'])
def api_get_document(document_name):
    if 'user_id' not in session:
        return jsonify({"status": "error", "message": "Unauthorized"}), 401
    
    user_id = session['user_id']
    uploaded = get_uploaded_documents(user_id)
    
    if document_name not in uploaded:
        return jsonify({"status": "error", "message": "Document not found"}), 404
    
    user_data_dir = get_user_data_dir(user_id)
    extracted_data = None
    
    if os.path.exists(user_data_dir):
        extracted_files = [f for f in os.listdir(user_data_dir) 
                         if f.startswith(document_name)]
        
        if extracted_files:
            extracted_files.sort(key=lambda x: os.path.getmtime(
                os.path.join(user_data_dir, x)), reverse=True)
            latest_file = extracted_files[0]
            filepath = os.path.join(user_data_dir, latest_file)
            
            with open(filepath, 'r') as f:
                extracted_data = json.load(f)
    
    response = {
        "status": "success",
        "document": {
            **get_document_info(user_id, document_name, uploaded[document_name]),
            "extracted_data": extracted_data
        }
    }
    
    return jsonify(response)

# Add new routes for document sharing
@app.route('/api/share', methods=['POST'])
def create_share_link():
    if 'user_id' not in session:
        return jsonify({"status": "error", "message": "Unauthorized"}), 401
    
    data = request.json
    if not data or 'documents' not in data:
        return jsonify({"status": "error", "message": "No documents specified"}), 400
    
    user_id = session['user_id']
    documents = data.get('documents', [])
    allow_download = data.get('allowDownload', True)
    expire_hours = int(data.get('expireHours', 24))
    
    # Verify documents exist
    uploaded = get_uploaded_documents(user_id)
    valid_docs = [doc for doc in documents if doc in uploaded]
    
    if not valid_docs:
        return jsonify({"status": "error", "message": "No valid documents selected"}), 400
    
    # Create share token
    share_data = {
        "user_id": user_id,
        "documents": valid_docs,
        "timestamp": datetime.utcnow().isoformat()
    }
    share_token = b64encode(json.dumps(share_data).encode()).decode()
    
    # Save share record
    share = SharedDocuments(
        owner_id=user_id,
        share_token=share_token,
        documents=json.dumps(valid_docs),
        allow_download=allow_download,
        expires_at=datetime.utcnow() + timedelta(hours=expire_hours)
    )
    db.session.add(share)
    db.session.commit()
    
    share_link = url_for('access_shared', token=share_token, _external=True)
    return jsonify({
        "status": "success",
        "share_link": share_link,
        "expires_at": share.expires_at.isoformat()
    })

@app.route('/shared/<token>')
def access_shared(token):
    try:
        share = SharedDocuments.query.filter_by(share_token=token).first()
        if not share:
            flash('Invalid share link', 'error')
            return redirect(url_for('index'))
            
        if not session.get('user_id'):
            flash('Please login to access shared documents', 'error')
            return redirect(url_for('login'))
            
        # Check if request already exists
        existing_request = ShareRequest.query.filter_by(
            owner_id=share.owner_id,
            requester_id=session['user_id'],
            status='pending'
        ).first()
        
        if not existing_request:
            # Create share request
            share_request = ShareRequest(
                owner_id=share.owner_id,
                requester_id=session['user_id'],
                documents=share.documents
            )
            db.session.add(share_request)
            
            # Create notification for owner
            notification = Notification(
                user_id=share.owner_id,
                type='share_request',
                message=f'User {session["user_name"]} requests to view your documents.',
                request_id=str(share_request.id)
            )
            db.session.add(notification)
            db.session.commit()
            
            flash('Request sent to document owner. Please wait for approval.', 'info')
            return redirect(url_for('index'))
            
        elif existing_request.status == 'approved':
            return render_template('shared_view.html',
                                documents=json.loads(share.documents),
                                owner=User.query.get(share.owner_id))
        else:
            flash('Your request is still pending approval.', 'info')
            return redirect(url_for('index'))
            
    except Exception as e:
        flash('Error accessing shared documents', 'error')
        return redirect(url_for('index'))

@app.route('/uploads/shared/<token>/<filename>')
def shared_file(token, filename):
    try:
        share = SharedDocuments.query.filter_by(share_token=token).first()
        if not share or share.expires_at < datetime.utcnow():
            return "Access denied", 403
        
        if not share.allow_download:
            return "Downloads not allowed", 403
        
        return send_from_directory(
            get_user_upload_dir(share.owner_id), 
            filename,
            as_attachment=True
        )
    
    except Exception:
        return "Error accessing file", 404

# Add new API routes for notifications
@app.route('/api/notifications')
def get_notifications():
    if 'user_id' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    notifications = Notification.query.filter_by(
        user_id=session['user_id']
    ).order_by(Notification.created_at.desc()).all()
    
    return jsonify([{
        "id": n.id,
        "type": n.type,
        "message": n.message,
        "read": n.read,
        "request_id": n.request_id,
        "created_at": n.created_at.isoformat()
    } for n in notifications])

@app.route('/api/notifications/read', methods=['POST'])
def mark_notifications_read():
    if 'user_id' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    Notification.query.filter_by(user_id=session['user_id']).update({"read": True})
    db.session.commit()
    return jsonify({"status": "success"})

@app.route('/api/share/approve/<request_id>', methods=['POST'])
def approve_share_request():
    if 'user_id' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    request = ShareRequest.query.get(request_id)
    if not request or request.owner_id != session['user_id']:
        return jsonify({"error": "Invalid request"}), 404
    
    request.status = 'approved'
    db.session.commit()
    
    # Create notification for requester
    notification = Notification(
        user_id=request.requester_id,
        type='share_approved',
        message=f'Your request to view documents has been approved.'
    )
    db.session.add(notification)
    db.session.commit()
    
    return jsonify({"status": "success"})

def get_secure_password_display(password_hash):
    """Return a secure display version of the password hash"""
    if len(password_hash) > 8:
        return f"{password_hash[:8]}..."
    return "********"

if __name__ == '__main__':
    app.run(debug=True)