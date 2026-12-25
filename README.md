# Smart Parking Management System

A web-based Smart Parking Management System developed using Python and Flask to provide parking availability monitoring, customer access, and staff management through a centralized dashboard.

## Project Overview

The Smart Parking Management System is designed to simplify parking space monitoring and management. It provides separate interfaces for customers and staff, allowing customers to view parking availability while staff can monitor parking activity and analyse parking data.

## Key Features

- **Role-Based Access:** Separate Customer and Staff portals.
- **Google Authentication:** Customer login using Google OAuth 2.0.
- **Parking Availability:** View available and occupied parking slots.
- **Staff Dashboard:** Monitor parking status and parking activity.
- **Parking History:** View historical parking events.
- **Analytics Dashboard:** Visualise parking statistics and usage patterns.
- **FAQ Support:** Customer assistance through the application.
- **Responsive Interface:** Dark-themed web interface.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | Web application framework |
| SQLite | Database |
| HTML5 | Frontend structure |
| CSS3 | Styling and interface |
| JavaScript | Frontend functionality |
| Chart.js | Data visualisation |
| Google OAuth 2.0 | Customer authentication |
| Git & GitHub | Version control |

## Project Structure

```text
Smart-Parking-System/
│
├── app.py
├── requirements.txt
├── .env.example
├── .gitignore
│
├── static/
│   ├── analytics.js
│   ├── customer.js
│   ├── history.js
│   ├── script.js
│   └── style.css
│
├── templates/
│   ├── customer.html
│   ├── customer_login.html
│   ├── history.html
│   ├── index.html
│   ├── role_select.html
│   └── staff_login.html
│
└── tests/
    └── test_auth.py
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/alwinj2023-cmd/Smart-Parking-System.git
```

### 2. Navigate to the project directory

```bash
cd Smart-Parking-System
```

### 3. Create a virtual environment

```bash
python -m venv .venv
```

### 4. Activate the virtual environment

**Windows PowerShell:**

```powershell
.venv\Scripts\Activate.ps1
```

### 5. Install dependencies

```bash
pip install -r requirements.txt
```

### 6. Configure environment variables

Create a `.env` file using `.env.example` as a reference.

Configure the required settings:

- `PARKING_SECRET_KEY`
- `PARKING_STAFF_PASSWORD`
- `PARKING_HTTPS`
- `GOOGLE_CLIENT_ID`
- `GOOGLE_CLIENT_SECRET`
- `GOOGLE_REDIRECT_URI`

Use your own credentials and keep the `.env` file private.

Google OAuth credentials must be configured in Google Cloud Console for authentication to work.

### 7. Run the application

```bash
python app.py
```

Open your browser and visit:

```text
http://127.0.0.1:5000
```

## Testing

Run the authentication tests using:

```bash
python -m unittest -v tests.test_auth
```

## Future Improvements

- Integration of automated parking-slot detection.
- Enhanced real-time parking monitoring.
- Improved analytics and reporting.
- Deployment with a production-ready hosting environment.

## Author

**Alwin J**

B.Tech – Data Science

GitHub: [alwinj2023-cmd](https://github.com/alwinj2023-cmd)

---

*Developed as a Smart Parking Management System project.*
