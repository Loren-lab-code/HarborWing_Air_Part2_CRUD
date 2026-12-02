# HarborWing Air — Part 2: CRUD Airline Management Application
**Course:** IT8 — Advanced Database Systems / Systems Integration  
**Project:** Final Drill (Part 2 — Build the CRUD Application)  
**Midterm Repository (Part 1 Schema & Seeding):** [https://github.com/Und3rY0U/HarborWing_Air_IT8_Midterm](https://github.com/Und3rY0U/HarborWing_Air_IT8_Midterm)  
**Live Application Tech Stack:** Python 3.12, Flask, MySQL Connector, HTML5 / Bootstrap 5, Jinja2, CSS3  

---

## 📌 Project Overview
This repository contains **Part 2** of the HarborWing Air database management system. Building upon the normalized 3NF MySQL relational database designed in **Part 1**, this web application delivers an intuitive, secure, full-stack CRUD (Create, Read, Update, Delete) interface for airline staff, dispatchers, and booking agents.

### Key Capabilities
- **Full Entity CRUD Operations:** Comprehensive management of Passengers, Booking Agents, Flight Schedules, Flight Legs, Flight Costs, Airports, Reservations, and Payments.
- **Many-to-Many Relationship Management:** Dynamic linking and unlinking of flight legs (`reservation_leg`) and payment transactions (`reservation_payment`) to reservations without deleting underlying records.
- **Accurate Aggregations:** Non-inflated calculation of total reservation costs, payments received, and outstanding balance without cartesian product distortion.
- **Enterprise-Grade Security:** 100% parameterized queries across all database operations, completely eliminating SQL injection vulnerabilities.
- **ACID Transaction Management:** Atomic transaction scopes with automatic rollback on error to protect data consistency.
- **Safe Deletion & Graceful Error Handling:** Translates raw MySQL engine errors (e.g. FK constraint violation code 1451, duplicate key code 1062, check constraint code 3819) into clear, actionable user alert banners.
- **Calendar & Operational Search:** Global search across passengers, reservations, schedules, and active calendar flight schedules.

---

## 🏗 System Architecture & Database Connection

The application connects directly to the live `harborwing_air` MySQL database created in Part 1.

```
┌────────────────────────────────────────────────────────┐
│                   HarborWing Web UI                    │
│      (Bootstrap 5 + Jinja2 Responsive Templates)       │
└───────────────────────────▲────────────────────────────┘
                            │ HTTP GET / POST
┌───────────────────────────▼────────────────────────────┐
│                  Flask Routing Engine                  │
│  (app.py - 41 endpoints: routes, validations, flashes) │
└───────────────────────────▲────────────────────────────┘
                            │ Parameterized Calls
┌───────────────────────────▼────────────────────────────┐
│           Database Service Layer (db.py)               │
│ - Connection Pooling / Factory (mysql-connector)       │
│ - Parameterized Query Execution (query_db)             │
│ - Atomic Transaction Scope (transaction_scope)         │
│ - Error Engine (parse_database_error: 1451, 1062, etc) │
└───────────────────────────▲────────────────────────────┘
                            │ Port 3306 (TCP)
┌───────────────────────────▼────────────────────────────┐
│               MySQL 8.4 Server Instance                │
│             Database: harborwing_air                   │
│   (11 Normalized Tables, Foreign Keys, CHECKs)         │
└────────────────────────────────────────────────────────┘
```

---

## ⚙️ Installation & Setup Instructions

### Prerequisites
1. **Python 3.10+** (Tested on Python 3.12)
2. **MySQL Server 8.0+** (Running locally on port 3306 with `harborwing_air` database populated from Part 1)
3. **Git** and modern web browser (Edge, Chrome, Firefox)

### Step 1: Clone or Navigate to Repository
```bash
git clone https://github.com/Joshua-Dalisay/HarborWing_Air_Part2_CRUD.git
cd HarborWing_Air_Part2_CRUD
```

### Step 2: Environment Configuration
Create your local environment file by copying `.env.example`:
```bash
copy .env.example .env
```
Edit `.env` to match your local MySQL server credentials:
```ini
DB_HOST=localhost
DB_PORT=3306
DB_NAME=harborwing_air
DB_USER=root
DB_PASSWORD=root
SECRET_KEY=harborwing_secure_secret_key_2026
```
> **Security Note:** `.env` contains local secrets and is excluded from git tracking via `.gitignore`. `.env.example` is committed as a reference template.

### Step 3: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 4: Run the Application
You can run the web server in either of two ways:

**Method A: One-Click Batch Launcher (Windows)**
Double-click `run_app.bat` in the project root folder.

**Method B: Command Line**
```bash
python app.py
```

Open your browser and navigate to:
```
http://localhost:5000
```

---

## 🔒 Developer Technical Documentation

### 1. SQL Query Translation & Parameterization
Every database operation in HarborWing Air is strictly separated from user inputs. SQL statements use parameterized `%s` placeholders; input values are passed as independent tuples directly to the MySQL driver protocol:

```python
# db.py - Parameterized query example
def query_db(query, args=(), one=False):
    conn = get_db_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query, args)  # Driver safely escapes values, preventing SQL Injection
        rv = cursor.fetchall()
        cursor.close()
        return (rv[0] if rv else None) if one else rv
    finally:
        conn.close()
```
**Why this prevents SQL Injection:** User-supplied inputs like `' OR '1'='1` or `; DROP TABLE passenger;` are treated purely as literal string data values rather than executable SQL syntax commands.

### 2. ACID Transaction Management
Complex business processes (such as deleting a reservation and its junction links, or booking an itinerary) use atomic transaction contexts:

```python
# db.py - Atomic context manager
@contextmanager
def transaction_scope():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        yield cursor
        conn.commit()      # Commit only if all operations inside block succeed
    except Exception as e:
        conn.rollback()    # Revert all changes immediately upon any exception
        raise e
    finally:
        cursor.close()
        conn.close()
```

### 3. Safe Deletion & Foreign Key Handling
When attempting to delete an entity that is referenced by active child records (e.g. deleting an airport that is part of scheduled flight legs), MySQL raises error code `1451` (`ER_ROW_IS_REFERENCED_2`). The application catches this error in `db.py` and returns a human-readable alert:

```python
if e.errno == errorcode.ER_ROW_IS_REFERENCED_2: # 1451
    return ("Cannot delete or modify this record because other active records depend on it "
            "(e.g., flight schedules, legs, or reservations reference this entity). "
            "Please reassign or delete the referencing records first.")
```

### 4. Non-Destructive Association Management (Link / Unlink)
A core requirement of Part 2 is the ability to remove associations without destroying underlying records:
- **Unlinking a Flight Leg:** Executes `DELETE FROM reservation_leg WHERE reservation_id = %s AND leg_id = %s`. The underlying `flight_leg` record and its flight schedule remain intact in the database.
- **Unlinking a Payment:** Executes `DELETE FROM reservation_payment WHERE reservation_id = %s AND payment_id = %s`. The underlying `payment` ledger transaction record remains permanently stored for financial audit logs.

### 5. Accurate Non-Inflated Financial Reporting
In reservations that contain multiple flight legs and multiple payments, naive SQL joins between `reservation_leg` and `reservation_payment` produce a Cartesian product that multiplies payment amounts by the number of legs.  
To prevent this, HarborWing Air aggregates costs and payments independently:
```sql
-- Leg Total Cost
SELECT COALESCE(SUM(c.base_fare + c.tax_amount + c.baggage_fee), 0) AS total_cost
FROM reservation_leg rl
JOIN flight_cost c ON rl.leg_id = c.leg_id
WHERE rl.reservation_id = %s;

-- Payment Total Received
SELECT COALESCE(SUM(p.amount), 0) AS total_paid
FROM reservation_payment rp
JOIN payment p ON rp.payment_id = p.payment_id
WHERE rp.reservation_id = %s;
```
Balance is computed as `total_cost - total_paid`, ensuring 100% financial accuracy.

## 📂 Project Directory Structure

```
HarborWing_Air_Part2_CRUD/
├── .env                     # Local environment variables (excluded from git)
├── .env.example             # Template environment variables for setup
├── .gitignore               # Excludes secrets, venv, and __pycache__
├── app.py                   # Main Flask application with 41 route endpoints
├── config.py                # Environment configuration loader
├── db.py                    # Database connection, query helpers, and error parser
├── README.md                # Comprehensive project and submission documentation
├── requirements.txt         # Python package dependencies
├── run_app.bat              # One-click Windows startup script
├── static/
│   ├── css/
│   │   └── style.css        # Aviation navy & cyan custom theme styling
│   └── js/
└── templates/
    ├── base.html            # Global navbar, flash messages, and layout shell
    ├── index.html           # Live statistics dashboard & 9-step drill checklist
    ├── agents/              # Booking Agent views (list, form)
    ├── airports/            # Airport views (list, form)
    ├── calendar/            # Flight schedule calendar view
    ├── costs/               # Flight cost management views
    ├── legs/                # Flight leg management views
    ├── passengers/          # Passenger views (list, form, detailed profile)
    ├── payments/            # Financial payment ledger views
    ├── reservations/        # Reservation views (list, form, complete detail view)
    └── schedules/           # Flight schedule views (list, form)
```

---

## ⚠️ Known Limitations & Future Enhancements
- **Seat Map Visualizer:** Seat numbers are entered as alphanumeric strings (e.g., `14B`). A graphic 2D aircraft seating chart could be added in a future release.
- **Automated Email Notifications:** E-tickets are currently generated and viewable in-app; integration with an SMTP mailer (e.g. SendGrid or Amazon SES) would enable automatic ticket dispatch upon reservation confirmation.
- **Role-Based Access Control (RBAC):** All administrative and agent actions are currently accessible within the drill dashboard; production deployment would incorporate user authentication with distinct roles (Dispatcher vs. Agent vs. Passenger).

---

## 👨‍💻 Author & Submission Information
- **Course:** IT8 — Advanced Database Systems / Systems Integration
- **Student GitHub:** [Joshua-Dalisay](https://github.com/Joshua-Dalisay)
- **Midterm Schema Repository:** [HarborWing_Air_IT8_Midterm](https://github.com/Und3rY0U/HarborWing_Air_IT8_Midterm)
- **Part 2 Application Repository:** [HarborWing_Air_Part2_CRUD](https://github.com/Joshua-Dalisay/HarborWing_Air_Part2_CRUD)
