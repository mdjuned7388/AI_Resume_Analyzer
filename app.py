from flask import Flask, render_template, request, send_file, redirect
import os
import re
import sqlite3
from datetime import datetime

from PyPDF2 import PdfReader
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from job_roles import JOB_ROLES


app = Flask(__name__)


# =====================================================
# FOLDERS
# =====================================================

UPLOAD_FOLDER = "uploads"
REPORT_FOLDER = "reports"

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["REPORT_FOLDER"] = REPORT_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(REPORT_FOLDER, exist_ok=True)


# =====================================================
# DATABASE
# =====================================================

DATABASE = "resume_history.db"


def get_db_connection():

    connection = sqlite3.connect(DATABASE)

    connection.row_factory = sqlite3.Row

    return connection


def init_db():

    connection = get_db_connection()

    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS history (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            filename TEXT,

            score INTEGER,

            ats_score INTEGER,

            message TEXT,

            ats_message TEXT,

            created_at TEXT,

            skills TEXT,

            matched_keywords TEXT,

            missing_keywords TEXT,

            suggestions TEXT,

            job_description TEXT,

            resume_text TEXT,

            job_role TEXT

        )
    """)

    connection.commit()


    # Check existing columns

    cursor.execute("PRAGMA table_info(history)")

    columns = [
        row["name"]
        for row in cursor.fetchall()
    ]


    # Add missing columns to old database

    required_columns = {

        "skills": "TEXT",

        "matched_keywords": "TEXT",

        "missing_keywords": "TEXT",

        "suggestions": "TEXT",

        "job_description": "TEXT",

        "resume_text": "TEXT",

        "job_role": "TEXT"

    }


    for column, data_type in required_columns.items():

        if column not in columns:

            cursor.execute(
                f"ALTER TABLE history ADD COLUMN {column} {data_type}"
            )


    connection.commit()

    connection.close()


# =====================================================
# GENERAL SKILLS
# =====================================================

GENERAL_SKILLS = [

    "Python",
    "Java",
    "C++",
    "JavaScript",
    "HTML",
    "CSS",
    "SQL",
    "MySQL",
    "Excel",
    "Machine Learning",
    "Data Science",
    "Artificial Intelligence",
    "React",
    "Node.js",
    "Flask",
    "Django",
    "Git",
    "GitHub",
    "Power BI",
    "Pandas",
    "NumPy"

]


# =====================================================
# HOME
# =====================================================

@app.route("/")
def home():

    connection = get_db_connection()


    total_resumes = connection.execute(
        """
        SELECT COUNT(*) AS total
        FROM history
        """
    ).fetchone()["total"]


    average_score = connection.execute(
        """
        SELECT AVG(score) AS average
        FROM history
        """
    ).fetchone()["average"]


    average_ats = connection.execute(
        """
        SELECT AVG(ats_score) AS average
        FROM history
        """
    ).fetchone()["average"]


    recent_resumes = connection.execute(
        """
        SELECT *
        FROM history
        ORDER BY id DESC
        LIMIT 5
        """
    ).fetchall()


    connection.close()


    if average_score is None:

        average_score = 0

    else:

        average_score = round(
            average_score
        )


    if average_ats is None:

        average_ats = 0

    else:

        average_ats = round(
            average_ats
        )


    return render_template(

        "index.html",

        total_resumes=total_resumes,

        average_score=average_score,

        average_ats=average_ats,

        recent_resumes=recent_resumes

    )


# =====================================================
# ANALYZE
# =====================================================

@app.route("/analyze", methods=["POST"])
def analyze():

    # -------------------------------------------------
    # FILE CHECK
    # -------------------------------------------------

    if "resume" not in request.files:

        return "No resume file selected"


    file = request.files["resume"]


    if file.filename == "":

        return "No resume file selected"


    if not file.filename.lower().endswith(".pdf"):

        return "Please upload a PDF file"


    # -------------------------------------------------
    # JOB ROLE
    # -------------------------------------------------

    job_role = request.form.get(
        "job_role",
        ""
    ).strip().lower()


    # -------------------------------------------------
    # JOB DESCRIPTION
    # -------------------------------------------------

    job_description = request.form.get(
        "job_description",
        ""
    ).strip()


    # -------------------------------------------------
    # GET ROLE SKILLS
    # -------------------------------------------------

    required_skills = []


    selected_role_name = "Custom Job"


    if job_role in JOB_ROLES:

        selected_role_name = JOB_ROLES[
            job_role
        ]["name"]


        required_skills = JOB_ROLES[
            job_role
        ]["skills"]


    # -------------------------------------------------
    # SAVE RESUME
    # -------------------------------------------------

    safe_filename = os.path.basename(
        file.filename
    )


    file_path = os.path.join(

        app.config["UPLOAD_FOLDER"],

        safe_filename

    )


    file.save(file_path)


    # -------------------------------------------------
    # READ PDF
    # -------------------------------------------------

    try:

        reader = PdfReader(
            file_path
        )


        resume_text = ""


        for page in reader.pages:

            text = page.extract_text()


            if text:

                resume_text += text + "\n"


    except Exception as error:

        return (
            "Error reading PDF: "
            + str(error)
        )


    resume_lower = resume_text.lower()


    # =================================================
    # RESUME SKILLS
    # =================================================

    found_skills = []


    for skill in GENERAL_SKILLS:

        skill_lower = skill.lower()


        if skill_lower in resume_lower:

            found_skills.append(
                skill
            )


    # =================================================
    # ROLE BASED ATS
    # =================================================

    matched_skills = []

    missing_skills = []


    if required_skills:

        for skill in required_skills:

            if skill.lower() in resume_lower:

                matched_skills.append(
                    skill
                )

            else:

                missing_skills.append(
                    skill
                )


        total_required = len(
            required_skills
        )


        total_matched = len(
            matched_skills
        )


        if total_required > 0:

            ats_score = round(

                (
                    total_matched
                    / total_required
                ) * 100

            )

        else:

            ats_score = 0


    else:

        # Custom Job Description

        job_lower = job_description.lower()


        job_words = re.findall(

            r"\b[a-zA-Z][a-zA-Z+#.-]{2,}\b",

            job_lower

        )


        resume_words = set(

            re.findall(

                r"\b[a-zA-Z][a-zA-Z+#.-]{2,}\b",

                resume_lower

            )

        )


        stop_words = {

            "the",
            "and",
            "for",
            "with",
            "you",
            "your",
            "are",
            "our",
            "this",
            "that",
            "from",
            "have",
            "has",
            "will",
            "job",
            "work",
            "role",
            "candidate",
            "looking",
            "using",
            "into",
            "their",
            "they",
            "all",
            "can",
            "should",
            "must",
            "about"

        }


        important_words = []


        for word in job_words:

            word = word.lower()


            if word not in stop_words:

                if word not in important_words:

                    important_words.append(
                        word
                    )


        for word in important_words:

            if word in resume_words:

                matched_skills.append(
                    word
                )

            else:

                missing_skills.append(
                    word
                )


        if important_words:

            ats_score = round(

                (
                    len(matched_skills)
                    / len(important_words)
                ) * 100

            )

        else:

            ats_score = 0


    # -------------------------------------------------
    # LIMIT ATS
    # -------------------------------------------------

    if ats_score > 100:

        ats_score = 100


    # =================================================
    # ATS MESSAGE
    # =================================================

    if ats_score >= 85:

        ats_message = "Excellent Job Match"

    elif ats_score >= 70:

        ats_message = "Strong Job Match"

    elif ats_score >= 50:

        ats_message = "Moderate Job Match"

    else:

        ats_message = "Low Job Match"


    # =================================================
    # SKILLS SCORE
    # =================================================

    if len(found_skills) >= 12:

        skills_score = 30

    elif len(found_skills) >= 9:

        skills_score = 25

    elif len(found_skills) >= 6:

        skills_score = 20

    elif len(found_skills) >= 3:

        skills_score = 15

    elif len(found_skills) >= 1:

        skills_score = 8

    else:

        skills_score = 0


    # =================================================
    # EDUCATION SCORE
    # =================================================

    education_words = [

        "education",
        "bca",
        "b.tech",
        "btech",
        "mca",
        "mba",
        "b.sc",
        "bsc",
        "bachelor",
        "master",
        "university",
        "college",
        "degree",
        "graduation"

    ]


    education_count = 0


    for word in education_words:

        if word in resume_lower:

            education_count += 1


    if education_count >= 5:

        education_score = 20

    elif education_count >= 3:

        education_score = 15

    elif education_count >= 1:

        education_score = 10

    else:

        education_score = 0


    # =================================================
    # EXPERIENCE SCORE
    # =================================================

    experience_words = [

        "experience",
        "internship",
        "intern",
        "job",
        "work experience",
        "employment",
        "developer",
        "worked"

    ]


    experience_count = 0


    for word in experience_words:

        if word in resume_lower:

            experience_count += 1


    if experience_count >= 5:

        experience_score = 20

    elif experience_count >= 3:

        experience_score = 15

    elif experience_count >= 1:

        experience_score = 10

    else:

        experience_score = 0


    # =================================================
    # CONTACT SCORE
    # =================================================

    email_pattern = (

        r"[A-Za-z0-9._%+-]+"
        r"@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"

    )


    phone_pattern = (
        r"\b[6-9][0-9]{9}\b"
    )


    email_found = re.search(

        email_pattern,

        resume_text

    )


    phone_found = re.search(

        phone_pattern,

        resume_text

    )


    contact_score = 0


    if email_found:

        contact_score += 5


    if phone_found:

        contact_score += 5


    # =================================================
    # CONTENT SCORE
    # =================================================

    sections = [

        "summary",
        "objective",
        "skills",
        "education",
        "experience",
        "projects"

    ]


    section_count = 0


    for section in sections:

        if section in resume_lower:

            section_count += 1


    if section_count >= 5:

        content_score = 10

    elif section_count >= 3:

        content_score = 7

    elif section_count >= 1:

        content_score = 4

    else:

        content_score = 0


    # =================================================
    # PROJECT SCORE
    # =================================================

    project_words = [

        "project",
        "projects",
        "developed",
        "created",
        "built",
        "application",
        "website",
        "system"

    ]


    project_count = 0


    for word in project_words:

        if word in resume_lower:

            project_count += 1


    if project_count >= 5:

        project_score = 10

    elif project_count >= 3:

        project_score = 7

    elif project_count >= 1:

        project_score = 4

    else:

        project_score = 0


    # =================================================
    # FINAL RESUME SCORE
    # =================================================

    score = (

        skills_score
        + education_score
        + experience_score
        + contact_score
        + content_score
        + project_score

    )


    # =================================================
    # RESUME MESSAGE
    # =================================================

    if score >= 85:

        message = "Excellent Resume"

    elif score >= 70:

        message = "Very Good Resume"

    elif score >= 55:

        message = "Good Resume"

    elif score >= 40:

        message = "Average Resume"

    else:

        message = "Needs Improvement"


    # =================================================
    # SUGGESTIONS
    # =================================================

    suggestions = []


    if skills_score < 20:

        suggestions.append(

            "Add more relevant technical skills "
            "for your target job."

        )


    if education_score < 15:

        suggestions.append(

            "Clearly mention your degree, "
            "college/university and education details."

        )


    if experience_score < 15:

        suggestions.append(

            "Add internship, training or practical "
            "experience if available."

        )


    if contact_score < 10:

        suggestions.append(

            "Make sure your email and phone number "
            "are clearly visible."

        )


    if project_score < 7:

        suggestions.append(

            "Add relevant projects and mention "
            "the technologies used."

        )


    if missing_skills:

        suggestions.append(

            "Consider adding these relevant skills "
            "if you genuinely have them: "
            + ", ".join(missing_skills[:8])

        )


    if not suggestions:

        suggestions.append(

            "Your resume is well structured. "
            "Keep tailoring it to each job."

        )


    # =================================================
    # SAVE DATABASE
    # =================================================

    connection = get_db_connection()


    connection.execute(

        """
        INSERT INTO history
        (
            filename,
            score,
            ats_score,
            message,
            ats_message,
            created_at,
            skills,
            matched_keywords,
            missing_keywords,
            suggestions,
            job_description,
            resume_text,
            job_role
        )

        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,

        (

            safe_filename,

            score,

            ats_score,

            message,

            ats_message,

            datetime.now().strftime(
                "%d-%m-%Y %I:%M %p"
            ),

            ", ".join(
                found_skills
            ),

            ", ".join(
                matched_skills
            ),

            ", ".join(
                missing_skills
            ),

            "||".join(
                suggestions
            ),

            job_description,

            resume_text,

            selected_role_name

        )

    )


    connection.commit()

    connection.close()


    # =================================================
    # RESULT
    # =================================================

    return render_template(

        "result.html",

        filename=safe_filename,

        score=score,

        message=message,

        skills=found_skills,

        missing_skills=missing_skills,

        resume_text=resume_text,

        skills_score=skills_score,

        education_score=education_score,

        experience_score=experience_score,

        contact_score=contact_score,

        content_score=content_score,

        project_score=project_score,

        suggestions=suggestions,

        ats_score=ats_score,

        ats_message=ats_message,

        matched_keywords=matched_skills,

        missing_keywords=missing_skills,

        job_description=job_description,

        job_role=selected_role_name

    )


# =====================================================
# HISTORY
# =====================================================

@app.route("/history")
def history():

    connection = get_db_connection()


    records = connection.execute(

        """
        SELECT *
        FROM history
        ORDER BY id DESC
        """

    ).fetchall()


    connection.close()


    return render_template(

        "history.html",

        history=records

    )


# =====================================================
# HISTORY DETAILS
# =====================================================

@app.route("/history/<int:history_id>")
def history_details(history_id):

    connection = get_db_connection()


    record = connection.execute(

        """
        SELECT *
        FROM history
        WHERE id = ?
        """,

        (history_id,)

    ).fetchone()


    connection.close()


    if record is None:

        return "Analysis record not found"


    skills = []


    if record["skills"]:

        skills = [

            item.strip()

            for item in record["skills"].split(",")

            if item.strip()

        ]


    matched_keywords = []


    if record["matched_keywords"]:

        matched_keywords = [

            item.strip()

            for item in record["matched_keywords"].split(",")

            if item.strip()

        ]


    missing_keywords = []


    if record["missing_keywords"]:

        missing_keywords = [

            item.strip()

            for item in record["missing_keywords"].split(",")

            if item.strip()

        ]


    suggestions = []


    if record["suggestions"]:

        suggestions = [

            item.strip()

            for item in record["suggestions"].split("||")

            if item.strip()

        ]


    return render_template(

        "history_details.html",

        record=record,

        skills=skills,

        matched_keywords=matched_keywords,

        missing_keywords=missing_keywords,

        suggestions=suggestions

    )


# =====================================================
# DELETE
# =====================================================

@app.route("/delete-history/<int:history_id>")
def delete_history(history_id):

    connection = get_db_connection()


    connection.execute(

        """
        DELETE FROM history
        WHERE id = ?
        """,

        (history_id,)

    )


    connection.commit()

    connection.close()


    return redirect("/history")


# =====================================================
# DOWNLOAD PDF REPORT
# =====================================================

@app.route("/download-report", methods=["POST"])
def download_report():

    filename = request.form.get(
        "filename",
        "resume"
    )


    score = request.form.get(
        "score",
        "0"
    )


    message = request.form.get(
        "message",
        ""
    )


    ats_score = request.form.get(
        "ats_score",
        "0"
    )


    ats_message = request.form.get(
        "ats_message",
        ""
    )


    connection = get_db_connection()


    record = connection.execute(

        """
        SELECT *
        FROM history
        WHERE filename = ?
        ORDER BY id DESC
        LIMIT 1
        """,

        (filename,)

    ).fetchone()


    connection.close()


    skills = []

    matched_keywords = []

    missing_keywords = []

    suggestions = []

    job_role = "Custom Job"


    if record:

        if record["skills"]:

            skills = [

                x.strip()

                for x in record["skills"].split(",")

                if x.strip()

            ]


        if record["matched_keywords"]:

            matched_keywords = [

                x.strip()

                for x in record["matched_keywords"].split(",")

                if x.strip()

            ]


        if record["missing_keywords"]:

            missing_keywords = [

                x.strip()

                for x in record["missing_keywords"].split(",")

                if x.strip()

            ]


        if record["suggestions"]:

            suggestions = [

                x.strip()

                for x in record["suggestions"].split("||")

                if x.strip()

            ]


        if record["job_role"]:

            job_role = record["job_role"]


    report_name = (
        "AI_Resume_Analysis_Report.pdf"
    )


    report_path = os.path.join(

        app.config["REPORT_FOLDER"],

        report_name

    )


    pdf = canvas.Canvas(

        report_path,

        pagesize=A4

    )


    width, height = A4


    y = height - 55


    # -------------------------------------------------
    # HEADER
    # -------------------------------------------------

    pdf.setFont(
        "Helvetica-Bold",
        24
    )


    pdf.drawString(

        50,
        y,
        "AI Resume Analyzer"

    )


    y -= 22


    pdf.setFont(
        "Helvetica",
        11
    )


    pdf.drawString(

        50,
        y,
        "Professional Resume Analysis Report"

    )


    y -= 20


    pdf.line(

        50,
        y,
        width - 50,
        y

    )


    y -= 30


    # -------------------------------------------------
    # BASIC INFORMATION
    # -------------------------------------------------

    pdf.setFont(
        "Helvetica-Bold",
        12
    )


    pdf.drawString(
        50,
        y,
        "Resume:"
    )


    pdf.setFont(
        "Helvetica",
        12
    )


    pdf.drawString(
        120,
        y,
        filename[:60]
    )


    y -= 20


    pdf.setFont(
        "Helvetica-Bold",
        12
    )


    pdf.drawString(
        50,
        y,
        "Job Role:"
    )


    pdf.setFont(
        "Helvetica",
        12
    )


    pdf.drawString(
        120,
        y,
        job_role[:50]
    )


    y -= 20


    pdf.setFont(
        "Helvetica-Bold",
        12
    )


    pdf.drawString(
        50,
        y,
        "Resume Score:"
    )


    pdf.setFont(
        "Helvetica",
        12
    )


    pdf.drawString(
        145,
        y,
        str(score) + "/100"
    )


    y -= 20


    pdf.setFont(
        "Helvetica-Bold",
        12
    )


    pdf.drawString(
        50,
        y,
        "ATS Score:"
    )


    pdf.setFont(
        "Helvetica",
        12
    )


    pdf.drawString(
        125,
        y,
        str(ats_score) + "%"
    )


    y -= 20


    pdf.setFont(
        "Helvetica-Bold",
        12
    )


    pdf.drawString(
        50,
        y,
        "ATS Result:"
    )


    pdf.setFont(
        "Helvetica",
        12
    )


    pdf.drawString(
        130,
        y,
        ats_message[:45]
    )


    y -= 35


    # -------------------------------------------------
    # SKILLS
    # -------------------------------------------------

    pdf.setFont(
        "Helvetica-Bold",
        16
    )


    pdf.drawString(
        50,
        y,
        "Detected Skills"
    )


    y -= 20


    pdf.setFont(
        "Helvetica",
        10
    )


    text = ", ".join(skills)


    if not text:

        text = "No skills detected."


    pdf.drawString(
        50,
        y,
        text[:100]
    )


    y -= 35


    # -------------------------------------------------
    # MATCHED
    # -------------------------------------------------

    pdf.setFont(
        "Helvetica-Bold",
        16
    )


    pdf.drawString(
        50,
        y,
        "Matched Skills"
    )


    y -= 20


    pdf.setFont(
        "Helvetica",
        10
    )


    text = ", ".join(
        matched_keywords
    )


    if not text:

        text = "No matched skills."


    pdf.drawString(
        50,
        y,
        text[:100]
    )


    y -= 35


    # -------------------------------------------------
    # MISSING
    # -------------------------------------------------

    pdf.setFont(
        "Helvetica-Bold",
        16
    )


    pdf.drawString(
        50,
        y,
        "Missing Skills"
    )


    y -= 20


    pdf.setFont(
        "Helvetica",
        10
    )


    text = ", ".join(
        missing_keywords
    )


    if not text:

        text = "No missing skills."


    pdf.drawString(
        50,
        y,
        text[:100]
    )


    y -= 35


    # -------------------------------------------------
    # SUGGESTIONS
    # -------------------------------------------------

    pdf.setFont(
        "Helvetica-Bold",
        16
    )


    pdf.drawString(
        50,
        y,
        "Suggestions"
    )


    y -= 20


    pdf.setFont(
        "Helvetica",
        10
    )


    for suggestion in suggestions:

        if y < 70:

            pdf.showPage()

            y = height - 60

            pdf.setFont(
                "Helvetica",
                10
            )


        pdf.drawString(

            55,
            y,
            "• " + suggestion[:100]

        )


        y -= 18


    # -------------------------------------------------
    # FOOTER
    # -------------------------------------------------

    pdf.setFont(
        "Helvetica",
        8
    )


    pdf.drawString(

        50,
        35,
        "Generated by AI Resume Analyzer"

    )


    pdf.save()


    return send_file(

        report_path,

        as_attachment=True,

        download_name=report_name

    )


# =====================================================
# START
# =====================================================

if __name__ == "__main__":

    init_db()

    app.run(
        debug=True
    )