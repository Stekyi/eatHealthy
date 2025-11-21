# Pressed & Fresh - Cold Press Juice & Meal Plan App

This is a simple but modern Streamlit web application for an online shop that:

- Sells **cold press juices** via a conversational chatbot interface
- Allows customers to **subscribe to a weekly low carb meal plan**
- Persists customers and orders in **Firebase Firestore**
- Provides a **manager console** to review orders, mark them as paid, and notify customers by email

## Features

### Customer chatbot (Streamlit)

- Chat-style UI built with `st.chat_message` and `st.chat_input`
- Customers can:
  - Choose **Cold Press Juice** or **Low Carb Meal Plan**
  - For juices: pick a **mandatory base** (cucumber, pineapple, orange, or coconut)
  - Add **2 or 3 fruits/vegetables** as additions
  - Specify quantity and add multiple juices to a basket
  - Identify themselves with their **telephone number** (customer ID)
  - Provide **name, gender, GPS location/address** if they are new
- A **pro forma invoice** is generated and stored as an order in Firestore
- The manager receives an email when a new order is booked

### Manager console

- Sidebar switch to enter **Manager console** mode
- List recent orders, filter by status
- For `booked` orders, manager can:
  - Set **delivery date** and **assigned rider**
  - Mark the order as **paid**
  - Optionally send a final invoice email to the customer

## Tech stack

- **Frontend**: [Streamlit](https://streamlit.io/)
- **Backend / DB**: [Firebase Firestore](https://firebase.google.com/docs/firestore) via `firebase-admin`
- **Email**: Simple SMTP using `smtplib` (e.g. Gmail or any SMTP provider)

## Setup

### 1. Create and configure a Firebase project

1. Go to Firebase console and create a project (free tier is fine).
2. Enable **Firestore** in *Native mode*.
3. Create a **service account** with role that can access Firestore.
4. Download the service account key JSON file, place it in this folder (e.g. `firebase-service-account.json`).
5. Set one of the following environment variables before running the app:

   ```bash
   set FIREBASE_CREDENTIALS_FILE=firebase-service-account.json   # Windows (cmd)
   $env:FIREBASE_CREDENTIALS_FILE="firebase-service-account.json" # PowerShell
   ```

   or use the standard:

   ```bash
   set GOOGLE_APPLICATION_CREDENTIALS=firebase-service-account.json
   ```

### 2. Configure SMTP for emails

The app uses standard SMTP parameters from environment variables:

- `SMTP_HOST`
- `SMTP_PORT` (default: 587)
- `SMTP_USER`
- `SMTP_PASSWORD`
- `SMTP_FROM` (From address, defaults to `SMTP_USER`)

If these are not configured, the app will still run but will only print a message instead of sending actual emails.

Example (PowerShell):

```powershell
$env:SMTP_HOST = "smtp.gmail.com"
$env:SMTP_PORT = "587"
$env:SMTP_USER = "your-email@gmail.com"
$env:SMTP_PASSWORD = "your-app-password"  # use an app-specific password
$env:SMTP_FROM = "Pressed & Fresh <your-email@gmail.com>"
```

You can also update the hardcoded `MANAGER_EMAIL` inside `app.py`.

### 3. Install dependencies

From this project directory:

```bash
pip install -r requirements.txt
```

### 4. Run the app

```bash
streamlit run app.py
```

Then open the local URL Streamlit prints in your browser.

- Use **Customer chat** mode (default) to place test orders via the chatbot.
- Switch to **Manager console** in the sidebar to simulate marking orders as paid and sending final invoices.

## Notes

- The pricing model is intentionally simple and can be adjusted in `app.py` (`BASE_PRICE`, `ADDITION_PRICE`, `price_per_week`).
- Firestore collections:
  - `customers` (document ID is the phone number)
  - `orders`
- The app is meant as a starting point; you can further refine the UI design, validations, and integrate real payment gateways.
