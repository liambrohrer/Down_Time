# DownTime ⏳

**Turning empty business capacity into affordable student experiences.**

FreePeriod is a student-focused booking platform that connects university students with local businesses offering discounted services during historically quiet periods.

Businesses upload historical booking data to identify periods of low demand. FreePeriod analyses occupancy patterns and recommends dynamic discounts to help businesses fill otherwise-empty slots while giving students access to more affordable experiences.

## 💡 The Problem

Local businesses frequently have unused capacity during quieter periods. Empty appointment slots, courts, tables and service bookings represent revenue that businesses cannot recover once the time has passed.

At the same time, university students are often looking for affordable activities and experiences that fit around their academic timetables.

FreePeriod connects these two problems:

- **Businesses:** Generate additional revenue from otherwise-empty capacity.
- **Students:** Access discounted experiences during their free time.

## 🚀 How It Works

### 1. Business Dashboard

Businesses create an account and upload historical booking records in CSV format.

FreePeriod processes this data to identify occupancy patterns across different days, times and services.

The dashboard provides:
- Historical occupancy statistics.
- Occupancy heatmaps showing demand by day and time.
- Suggested discounts for individual booking slots.
- Customisable maximum discount limits.
- The ability to approve and publish recommended offers.
- Management of active offers and student bookings.

### 2. Dynamic Pricing

FreePeriod calculates suggested discounts based on historical vacancy.

The current pricing model uses a linear relationship between historical vacancy and the maximum discount selected by the business.

\[
D = M \times E
\]

Where:

- \(D\) = Suggested discount percentage.
- \(M\) = Maximum permitted discount.
- \(E\) = Historical proportion of empty slots.

Discounted prices are calculated using:

\[
P_{\text{discounted}} =
P_{\text{normal}}\left(1-\frac{D}{100}\right)
\]

A business-defined minimum price ensures that recommended prices never fall below an acceptable threshold.

### 3. Student Experience

Students can access available offers through the student interface.

The platform is designed to:
- Verify students using university email addresses.
- Allow students to enter their academic timetables.
- Display available discounted experiences.
- Identify offers that fit around students' schedules.
- Allow students to book available slots.

### 4. Booking and Revenue

Once a student books an offer, the booking is recorded and the slot is marked as booked.

The business dashboard tracks:
- Published offers.
- Completed bookings.
- Revenue recovered from previously empty slots.
- Savings generated for students.

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application and pricing logic |
| Streamlit | Interactive web application |
| SQLite | Database and booking management |
| Pandas | Historical booking data processing |
| Plotly | Occupancy heatmaps and visualisations |
| Git & GitHub | Version control and collaboration |
| Streamlit Community Cloud | Application deployment |

## 📁 Project Structure

```text
Down_Time/
│
├── app.py
│
├── pages/
│   ├── home.py
│   ├── business_dashboard.py
│   └── student_timetable.py
│
├── src/
│   ├── __init__.py
│   ├── database.py
│   ├── auth.py
│   ├── pricing.py
│   └── data_processing.py
│
├── data/
│   └── downtime.db
│
├── requirements.txt
└──
