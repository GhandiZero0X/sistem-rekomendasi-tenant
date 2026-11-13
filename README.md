# 🏬 Airport Tenant Recommendation System

This project is an implementation of an **Airport Tenant Recommendation System** built using **Python, Flask, and Machine Learning (Clustering + Content-Based Filtering)**. The system is designed to help airport management perform tenant analysis, provide automated recommendations, and manage tenant and user data efficiently and securely.

---

## 🚀 Key Features

### 🧠 Machine Learning & Recommendations
- **Automated Preprocessing**  
  The dataset is automatically updated and processed (encoding, scaling, feature extraction) whenever data changes occur.
- **Tenant Clustering**  
  Utilizes:
  - **KMeans** for grouping popular & new tenants  
  - Evaluation using **Silhouette**, **Calinski-Harabasz**, and **Davies-Bouldin** scores
- **Content-Based Filtering (CBF)**  
  Tenant recommendations based on:
  - Location (Terminal 1, 2, etc.)
  - Activity type (Food, Shopping, Services)
  - Price range
- **Dynamic Recommendations**  
  Displays the top-10 popular tenants selected based on **rating**, **number of reviews**, and **feature weights**.

---

### 🔐 Authentication & Security
- **Admin / Superadmin Login & Registration**  
  Authentication system utilizing **bcrypt** for password hashing and **JWT tokens** for login sessions.
- **Approval System (Superadmin)**  
  Superadmins can approve admin accounts before they become active.
- **Rate Limiting**  
  Limits login attempts to 5 times per minute per IP using `flask-limiter`.
- **Session & Token Handling**  
  Tokens are stored in sessions with a specified expiration time.
- **Secure Logout**  
  Clears sessions and JWTs from the browser.

---

### 👥 User Management
Complete CRUD operations for user data:
- Add single / batch users  
- Update user data  
- Deactivate users (soft delete)  
- Download user datasets in the following formats:
  - `.csv`
  - `.xlsx`  
- Automatic password hashing and approval status for access control.

---

### 🏪 Tenant Management
Complete CRUD operations for tenant data:
- Add single / batch tenants  
- Update & delete tenants  
- Automatic ID reindexing after deletion  
- Export tenant datasets to the following formats:
  - `.csv` (directly from the browser)
  - `.xlsx` (Excel-friendly)

---

### 📊 Analytics Dashboard
Statistics and analytical metrics for Superadmins & Admins:
- Total number of tenants & users  
- Tenant distribution based on **business type**, **terminal**, and **price range**  
- Average rating & total reviews  
- User approval status and roles (admin/superadmin)

---

### 🧩 Additional Technical Features
- **Automated File Watcher**  
  Monitors changes to the dataset file (`processed_tenant_data.csv`) and automatically re-runs *preprocessing*.
- **HTTP Security Headers**  
  Implements `Flask-Talisman` for CSP, HSTS, and cookie security.
- **Login Endpoint Rate Limiting**  
  Protection against brute-force login attacks.
- **JWT-based Authentication Middleware**  
  Secures every route requiring authorization.
- **Image Lazy Loading**  
  Display optimization for efficiency when loading large amounts of tenant data.

---

## 📂 Directory Structure

```bash
sistem-rekomendasi-tenant/
│── controllers/
│   ├── algoritmaControllers.py
│   ├── authController.py
│   ├── dashboardController.py
│   ├── dataController.py
│   ├── datasetController.py
│   ├── userController.py
│── data/
│   ├── processed_tenant_data.csv
│   ├── processed_tenant_last.csv
│   ├── tenant_preprocessed.csv
│   ├── content_features.npy
│   ├── encoder.pkl
│   ├── scaler.pkl
│   ├── users.csv
│── middlewares/
│   └── auth_middleware.py
│── routes/
│   └── routes.py
│── services/
│   ├── preprocessing.py
│   ├── init_admin.py
│   ├── keysecrets.py
│   ├── watcher.py
│── static/
│   ├── css/
│   ├── fonts/
│   ├── images/
│   └── js/
│── templates/
│   ├── layout/
│   ├── pages/
│   ├── partials/
│   └── index.html
│── utils/
│   └── jwt_utils.py
│── __init__.py
│── .env.example
│── .gitignore
│── .hintrc
│── app.py
│── catatan.txt
│── README.md
└── requirement.txt
```

---

## ⚙️ Installation & Setup

1. Clone the repository:
   ```bash
   git clone https://github.com/GhandiZero0X/sistem-rekomendasi-tenant.git
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Create the `.env` file:
   ```bash
   cp .env.example .env
   ```
4. Generate secret keys:
   ```bash
   python services/keysecrets.py
   ```
5. Enter the generated secret keys into the `.env` file according to their respective types.
6. Run data preprocessing:
   ```bash
   python services/preprocessing.py
   ```
7. Run the Flask application:
   ```bash
   python app.py
   ```