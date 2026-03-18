# Digital Learning Portal

A web-based e-library management system built with Python Flask and SQLite.

## Tech Stack
- **Backend**: Python 3.x + Flask
- **Database**: SQLite
- **Frontend**: HTML, CSS, JavaScript

## Features
- User Registration & Login
- Book Catalog with Search & Filter by Category
- Book Upload & Download (PDF, EPUB, DOCX)
- Admin Dashboard (Add, Edit, Delete Books)
- Admin User Management
- Borrow/Download Records

## Setup Instructions

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the Application
```bash
python app.py
```

### 3. Open in Browser
```
http://127.0.0.1:5000
```

## Default Admin Credentials
- **Email**: admin@dlp.com
- **Password**: admin123

## Project Structure
```
digital_learning_portal/
├── app.py                  # Main Flask application
├── requirements.txt
├── instance/
│   └── library.db          # SQLite database (auto-created)
├── static/
│   ├── css/style.css
│   ├── js/main.js
│   └── uploads/            # Uploaded book files
└── templates/
    ├── base.html
    ├── login.html
    ├── register.html
    ├── dashboard.html
    ├── books.html
    ├── book_detail.html
    ├── admin_dashboard.html
    ├── admin_books.html
    ├── admin_users.html
    ├── add_book.html
    └── edit_book.html
```
