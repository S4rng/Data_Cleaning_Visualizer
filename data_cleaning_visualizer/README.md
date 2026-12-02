# DataLab — Data Cleaning & Visualization

A beginner-friendly Flask web app for uploading CSV/Excel datasets, cleaning data with pandas, and generating charts with Matplotlib.

## Features
- Upload CSV and XLSX files
- Dataset overview: row count, columns, missing values and duplicates
- Remove duplicate records
- Trim whitespace from text fields
- Handle missing values: keep, drop rows, mean, median or zero
- Preview the first 10 rows and column data types
- Histogram, category-count bar chart, line chart, scatter plot and correlation heatmap
- Download the active dataset as CSV

## Setup (Windows / VS Code)

1. Extract the ZIP and open the `data_cleaning_visualizer` folder in VS Code.
2. Open a terminal in that folder.
3. Create and activate a virtual environment:

   ```powershell
   python -m venv venv
   .\venv\Scripts\activate
   ```

4. Install the packages:

   ```powershell
   pip install -r requirements.txt
   ```

5. Start the website:

   ```powershell
   python app.py
   ```

6. Open this address in your browser:

   `http://127.0.0.1:5000`

## Notes
- The app runs locally; uploaded files are stored in the `uploads/` directory.
- The app is intended as a learning/demo project, not a public production deployment.
- For production, configure a strong `SECRET_KEY`, add authentication/CSRF protection, validate file contents, and implement upload cleanup and per-user storage.
- CSV is the download format, including when the source was an Excel workbook.
