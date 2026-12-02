import os
import uuid
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from flask import Flask, flash, redirect, render_template, request, send_file, session, url_for
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")
BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
CHART_DIR = BASE_DIR / "static" / "generated"
UPLOAD_DIR.mkdir(exist_ok=True)
CHART_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_EXTENSIONS = {"csv", "xlsx"}
MAX_FILE_SIZE = 16 * 1024 * 1024
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE = 30 * 1024 * 1024


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def current_path():
    name = session.get("data_file")
    if not name:
        return None
    path = UPLOAD_DIR / name
    return path if path.exists() else None


def load_dataframe(path):
    if path.suffix.lower() == ".xlsx":
        return pd.read_excel(path)
    return pd.read_csv(path)


def save_dataframe(df):
    name = f"{uuid.uuid4().hex}.csv"
    path = UPLOAD_DIR / name
    df.to_csv(path, index=False)
    session["data_file"] = name
    return path


def dataframe_summary(df):
    return {
        "rows": len(df),
        "columns": len(df.columns),
        "missing": int(df.isna().sum().sum()),
        "duplicates": int(df.duplicated().sum()),
        "memory": round(df.memory_usage(deep=True).sum() / 1024, 1),
        "column_names": list(df.columns),
        "missing_by_column": {str(k): int(v) for k, v in df.isna().sum().items()},
    }


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        uploaded = request.files.get("file")
        if not uploaded or not uploaded.filename:
            flash("Choose a CSV or Excel file first.", "error")
            return redirect(url_for("index"))
        if not allowed_file(uploaded.filename):
            flash("Unsupported file. Please upload a .csv or .xlsx file.", "error")
            return redirect(url_for("index"))
        safe_name = secure_filename(uploaded.filename)
        stored_name = f"{uuid.uuid4().hex}_{safe_name}"
        path = UPLOAD_DIR / stored_name
        uploaded.save(path)
        try:
            df = load_dataframe(path)
            if df.empty or len(df.columns) == 0:
                raise ValueError("The uploaded file has no data.")
            session["data_file"] = stored_name
            session.pop("cleaned_file", None)
            flash(f"Loaded {safe_name} successfully.", "success")
        except Exception as exc:
            path.unlink(missing_ok=True)
            flash(f"Could not read this file: {exc}", "error")
        return redirect(url_for("index"))

    path = current_path()
    if path:
        try:
            df = load_dataframe(path)
            summary = dataframe_summary(df)
            preview = df.head(10).fillna("").to_dict(orient="records")
            columns = list(df.columns)
            dtypes = {str(k): str(v) for k, v in df.dtypes.items()}
            return render_template("index.html", summary=summary, preview=preview,
                                   columns=columns, dtypes=dtypes,
                                   chart=request.args.get("chart"),
                                   chart_url=session.get("chart_url"))
        except Exception:
            session.pop("data_file", None)
    return render_template("index.html", summary=None, preview=None, columns=[], dtypes={},
                           chart=None, chart_url=None)


@app.route("/clean", methods=["POST"])
def clean():
    path = current_path()
    if not path:
        flash("Upload a dataset before cleaning it.", "error")
        return redirect(url_for("index"))
    try:
        df = load_dataframe(path)
        if request.form.get("drop_duplicates") == "yes":
            df = df.drop_duplicates()
        if request.form.get("trim_text") == "yes":
            for col in df.select_dtypes(include=["object"]).columns:
                df[col] = df[col].map(lambda value: value.strip() if isinstance(value, str) else value)

        missing_action = request.form.get("missing_action", "keep")
        if missing_action == "drop":
            df = df.dropna()
        elif missing_action in {"mean", "median", "zero"}:
            numeric_cols = df.select_dtypes(include="number").columns
            if missing_action == "mean":
                df[numeric_cols] = df[numeric_cols].fillna(df[numeric_cols].mean())
            elif missing_action == "median":
                df[numeric_cols] = df[numeric_cols].fillna(df[numeric_cols].median())
            else:
                df[numeric_cols] = df[numeric_cols].fillna(0)
            # Fill remaining text/category columns with their mode, when available.
            for col in df.select_dtypes(exclude="number").columns:
                if df[col].isna().any() and not df[col].mode().empty:
                    df[col] = df[col].fillna(df[col].mode().iloc[0])

        save_dataframe(df)
        session.pop("chart_url", None)
        flash("Cleaning applied. Your cleaned dataset is now active.", "success")
    except Exception as exc:
        flash(f"Cleaning failed: {exc}", "error")
    return redirect(url_for("index"))


@app.route("/visualize", methods=["POST"])
def visualize():
    path = current_path()
    if not path:
        flash("Upload a dataset before creating a chart.", "error")
        return redirect(url_for("index"))
    try:
        df = load_dataframe(path)
        chart_type = request.form.get("chart_type", "histogram")
        x_col = request.form.get("x_col")
        y_col = request.form.get("y_col")
        plt.figure(figsize=(9, 5.2))
        if chart_type == "histogram":
            col = x_col or df.select_dtypes(include="number").columns[0]
            df[col].dropna().plot(kind="hist", bins=20, edgecolor="white")
            plt.xlabel(col)
        elif chart_type == "bar":
            if not x_col:
                raise ValueError("Choose a column for the bar chart.")
            counts = df[x_col].astype(str).value_counts().head(15)
            counts.plot(kind="bar")
            plt.xlabel(x_col)
            plt.ylabel("Count")
        elif chart_type == "line":
            if not x_col or not y_col:
                raise ValueError("Choose both X and Y columns for a line chart.")
            plt.plot(df[x_col], df[y_col], marker="o", linewidth=1.5)
            plt.xlabel(x_col)
            plt.ylabel(y_col)
            plt.xticks(rotation=30, ha="right")
        elif chart_type == "scatter":
            if not x_col or not y_col:
                raise ValueError("Choose both X and Y columns for a scatter plot.")
            plt.scatter(df[x_col], df[y_col], alpha=0.7)
            plt.xlabel(x_col)
            plt.ylabel(y_col)
        elif chart_type == "correlation":
            numeric = df.select_dtypes(include="number")
            if numeric.shape[1] < 2:
                raise ValueError("Correlation heatmap needs at least two numeric columns.")
            corr = numeric.corr()
            image = plt.imshow(corr, cmap="coolwarm", vmin=-1, vmax=1)
            plt.colorbar(image)
            plt.xticks(range(len(corr.columns)), corr.columns, rotation=35, ha="right")
            plt.yticks(range(len(corr.columns)), corr.columns)
            for i in range(len(corr.columns)):
                for j in range(len(corr.columns)):
                    plt.text(j, i, f"{corr.iloc[i, j]:.2f}", ha="center", va="center", fontsize=8)
        plt.title(chart_type.replace("_", " ").title())
        plt.tight_layout()
        filename = f"{uuid.uuid4().hex}.png"
        output = CHART_DIR / filename
        plt.savefig(output, dpi=140, bbox_inches="tight")
        plt.close()
        session["chart_url"] = url_for("static", filename=f"generated/{filename}")
    except Exception as exc:
        plt.close("all")
        flash(f"Could not create chart: {exc}", "error")
    return redirect(url_for("index"))


@app.route("/download")
def download():
    path = current_path()
    if not path:
        flash("There is no dataset to download.", "error")
        return redirect(url_for("index"))
    df = load_dataframe(path)
    output = UPLOAD_DIR / "cleaned_dataset.csv"
    df.to_csv(output, index=False)
    return send_file(output, as_attachment=True, download_name="cleaned_dataset.csv")


@app.route("/reset")
def reset():
    session.pop("data_file", None)
    session.pop("chart_url", None)
    session.pop("cleaned_file", None)
    flash("Dataset cleared from this session.", "success")
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)
