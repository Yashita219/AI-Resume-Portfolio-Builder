
import os
import re
import json
import time
import random
import html
from io import BytesIO
from urllib.parse import urlparse

import streamlit as st
from google import genai

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    HRFlowable,
    Table,
    TableStyle
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle


# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="AI Resume & Portfolio Builder",
    page_icon="📄",
    layout="wide"
)

st.title("AI Resume & Portfolio Builder")
st.caption("Create professional resumes and portfolios using AI.")


# ==================================================
# GEMINI CONFIGURATION
# ==================================================

def get_api_key():
    try:
        return st.secrets.get("GEMINI_API_KEY", "")
    except Exception:
        return os.getenv("GEMINI_API_KEY", "")


API_KEY = get_api_key()

# Model recommended by the error message you received.
MODEL_NAME = "gemini-3.5-flash-lite"

client = genai.Client(api_key=API_KEY) if API_KEY else None


def generate_ai_content(prompt, max_attempts=3):

    if client is None:
        raise ValueError(
            "Gemini API key not configured. "
            "Add GEMINI_API_KEY to Streamlit secrets."
        )

    last_error = None

    for attempt in range(max_attempts):

        try:
            response = client.interactions.create(
                model=MODEL_NAME,
                input=prompt,
                store=False
            )

            result = response.output_text

            if not result:
                raise ValueError("Gemini returned an empty response.")

            return result.strip()

        except Exception as error:

            last_error = error
            message = str(error).upper()

            retryable = any(
                code in message
                for code in [
                    "503",
                    "UNAVAILABLE",
                    "429",
                    "RESOURCE_EXHAUSTED",
                    "500",
                    "INTERNAL",
                    "502",
                    "504"
                ]
            )

            if not retryable or attempt == max_attempts - 1:
                break

            delay = min(2 ** (attempt + 1), 12)
            time.sleep(delay + random.uniform(0, 1))

    message = str(last_error)

    if "503" in message or "UNAVAILABLE" in message.upper():
        raise RuntimeError(
            "Gemini is temporarily overloaded. "
            "Automatic retries were attempted. Please try again later."
        )

    if "429" in message or "RESOURCE_EXHAUSTED" in message.upper():
        raise RuntimeError(
            "Gemini API quota or rate limit reached. "
            "Check your Google AI Studio usage."
        )

    if "404" in message or "NOT_FOUND" in message.upper():
        raise RuntimeError(
            f"Model {MODEL_NAME} is unavailable for your API key. "
            "Verify the available model names in Google AI Studio."
        )

    raise RuntimeError(f"Gemini error: {message}")


# ==================================================
# JSON HANDLING
# ==================================================

def extract_json(text):

    text = str(text).strip()

    text = re.sub(
        r"^```(?:json)?\s*",
        "",
        text,
        flags=re.IGNORECASE
    )

    text = re.sub(r"\s*```$", "", text)

    start = text.find("{")
    end = text.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("AI did not return valid JSON.")

    return json.loads(text[start:end + 1])


def normalize_list(value):

    if isinstance(value, list):
        return "\n".join(
            str(item).strip()
            for item in value
            if str(item).strip()
        )

    return str(value or "")


# ==================================================
# AI RESUME GENERATION
# ==================================================

def generate_ai_resume(data):

    prompt = f"""
You are a professional resume writer.

Create professional and ATS-friendly resume content
using ONLY the information provided.

Do not invent qualifications, experience,
achievements, certifications, metrics or skills.

Return valid JSON only:

{{
    "summary": "Professional summary",
    "skills": ["Skill 1", "Skill 2"],
    "projects": ["Project 1"],
    "experience": ["Experience 1"]
}}

Candidate information:

{json.dumps(data, indent=2)}

Job Description:

{data.get("job_description", "Not provided")}

Instructions:

1. Use professional language.
2. Keep the summary concise.
3. Use action-oriented wording.
4. Preserve project details.
5. Use relevant keywords only when supported.
6. Do not generate a cover letter.
7. Return JSON without Markdown fences.
"""

    result = extract_json(generate_ai_content(prompt))

    return {
        "summary": str(
            result.get("summary") or data["summary"]
        ),
        "skills": normalize_list(
            result.get("skills", data["skills"])
        ),
        "projects": normalize_list(
            result.get("projects", data["projects"])
        ),
        "experience": normalize_list(
            result.get("experience", data["experience"])
        )
    }


# ==================================================
# AI ATS REVIEW
# ==================================================

def generate_ai_ats_review(resume, job_description):

    prompt = f"""
Act as a professional ATS resume reviewer.

Compare this resume with the job description.

RESUME:
{resume}

JOB DESCRIPTION:
{job_description}

Provide:

1. Relevant skills identified.
2. Missing important keywords.
3. Resume strengths.
4. Areas requiring improvement.
5. Specific suggestions.

Do not invent candidate experience.
Do not generate a cover letter.
"""

    return generate_ai_content(prompt)


# ==================================================
# HELPER FUNCTIONS
# ==================================================

def safe(value):

    return html.escape(
        str(value or "")
    ).replace("\n", "<br/>")


def make_bullets(value):

    items = [
        line.strip().lstrip("•- ").strip()
        for line in str(value or "").splitlines()
        if line.strip()
    ]

    return "<br/>".join(
        f"• {safe(item)}"
        for item in items
    )


def safe_url(value):

    value = str(value or "").strip()

    if not value:
        return ""

    if "://" not in value:
        value = "https://" + value

    parsed = urlparse(value)

    if parsed.scheme in ("http", "https") and parsed.netloc:
        return value

    return ""


# ==================================================
# RESUME TEMPLATE
# ==================================================

template = st.selectbox(
    "Choose Resume Template",
    [
        "ATS Simple Template",
        "Modern Blue Template",
        "Two Column Professional Template"
    ]
)


# ==================================================
# PERSONAL DETAILS
# ==================================================

st.header("Personal Details")

name = st.text_input("Full Name")
role = st.text_input("Career Role / Job Title")
email = st.text_input("Email")
phone = st.text_input("Phone Number")
linkedin = st.text_input("LinkedIn URL")
github = st.text_input("GitHub URL")


# ==================================================
# EDUCATION DETAILS
# ==================================================

st.header("Education Details")

degree_options = [
    "B.Tech Computer Science Engineering (CSE)",
    "B.Tech Information Technology (IT)",
    "B.Tech Artificial Intelligence & Machine Learning (AIML)",
    "B.Tech Data Science",
    "B.Tech Electronics & Communication Engineering (ECE)",
    "B.Tech Electrical Engineering (EE)",
    "B.Tech Mechanical Engineering (ME)",
    "B.Tech Civil Engineering",
    "BCA",
    "MCA",
    "B.Sc Computer Science",
    "M.Sc Computer Science",
    "B.Sc Information Technology",
    "B.Sc Data Science",
    "BBA",
    "MBA",
    "B.Com",
    "M.Com",
    "BA",
    "MA",
    "B.Pharm",
    "D.Pharm",
    "MBBS",
    "BDS",
    "LLB",
    "BA LLB",
    "B.Ed",
    "Diploma in Computer Science",
    "Diploma in Engineering",
    "Other"
]

degree_option = st.selectbox(
    "Select Course",
    degree_options
)

degree = (
    st.text_input("Enter Course Name")
    if degree_option == "Other"
    else degree_option
)


college_options = [
    "Graphic Era University",
    "Graphic Era Hill University",
    "Delhi University",
    "Jawaharlal Nehru University (JNU)",
    "Banaras Hindu University (BHU)",
    "Aligarh Muslim University (AMU)",
    "Indian Institute of Technology (IIT)",
    "National Institute of Technology (NIT)",
    "IIIT Allahabad",
    "IIIT Hyderabad",
    "Amity University",
    "Lovely Professional University (LPU)",
    "Chandigarh University",
    "Sharda University",
    "Galgotias University",
    "UPES Dehradun",
    "DIT University",
    "Uttaranchal University",
    "Bennett University",
    "Manipal University",
    "VIT Vellore",
    "SRM University",
    "Anna University",
    "University of Mumbai",
    "University of Calcutta",
    "Osmania University",
    "Jadavpur University",
    "Christ University",
    "Symbiosis University",
    "Other"
]

college_option = st.selectbox(
    "Select University / College",
    college_options
)

college = (
    st.text_input("Enter University / College Name")
    if college_option == "Other"
    else college_option
)

degree_year = st.text_input(
    "Degree Year",
    placeholder="2023-Present"
)

cgpa = st.text_input("CPI / CGPA")

school12 = st.text_input("Class XII School")
year12 = st.text_input("Class XII Year")
percent12 = st.text_input("Class XII Percentage")

school10 = st.text_input("Class X School")
year10 = st.text_input("Class X Year")
percent10 = st.text_input("Class X Percentage")


# ==================================================
# RESUME INFORMATION
# ==================================================

st.header("Resume Details")

summary = st.text_area("Professional Summary")

skills = st.text_area(
    "Technical Skills",
    placeholder="Python\nC++\nSQL"
)

projects = st.text_area(
    "Projects",
    placeholder="Project name and description"
)

experience = st.text_area("Internship / Experience")

certifications = st.text_area("Certifications")

achievements = st.text_area("Achievements")

job_description = st.text_area(
    "Paste Job Description for ATS Analysis"
)


# ==================================================
# COLLECT DATA
# ==================================================

data = {
    "name": name,
    "role": role,
    "email": email,
    "phone": phone,
    "linkedin": linkedin,
    "github": github,
    "degree": degree,
    "college": college,
    "degree_year": degree_year,
    "cgpa": cgpa,
    "school12": school12,
    "year12": year12,
    "percent12": percent12,
    "school10": school10,
    "year10": year10,
    "percent10": percent10,
    "summary": summary,
    "skills": skills,
    "projects": projects,
    "experience": experience,
    "certifications": certifications,
    "achievements": achievements,
    "job_description": job_description
}


# ==================================================
# BUILD RESUME TEXT
# ==================================================

def build_resume_text(d):

    return f"""
PERSONAL DETAILS
Name: {d['name']}
Role: {d['role']}
Email: {d['email']}
Phone: {d['phone']}
LinkedIn: {d['linkedin']}
GitHub: {d['github']}

EDUCATION
Degree: {d['degree']}
College: {d['college']}
Year: {d['degree_year']}
CGPA: {d['cgpa']}
Class XII: {d['school12']} {d['year12']} {d['percent12']}
Class X: {d['school10']} {d['year10']} {d['percent10']}

PROFESSIONAL SUMMARY
{d['summary']}

TECHNICAL SKILLS
{d['skills']}

PROJECTS
{d['projects']}

EXPERIENCE
{d['experience']}

CERTIFICATIONS
{d['certifications']}

ACHIEVEMENTS
{d['achievements']}
"""


# ==================================================
# ATS SCORE
# ==================================================

def ats_score(resume_text, job_description):

    score = 0
    suggestions = []

    resume = resume_text.lower()
    job = (job_description or "").lower()

    resume_words = set(
        re.findall(r"\b[a-zA-Z][a-zA-Z0-9+#.]*\b", resume)
    )

    job_words = set(
        re.findall(r"\b[a-zA-Z][a-zA-Z0-9+#.]*\b", job)
    )

    stop_words = {
        "the", "and", "is", "are", "to", "of", "in",
        "for", "with", "a", "an", "on", "at", "by",
        "or", "be", "as", "from"
    }

    resume_words -= stop_words
    job_words -= stop_words

    if job_words:

        matched = resume_words.intersection(job_words)

        score += min(
            int(len(matched) / len(job_words) * 40),
            40
        )

        missing = sorted(job_words - resume_words)

        if missing:
            suggestions.append(
                "Review relevant job keywords: "
                + ", ".join(missing[:10])
            )

    else:
        suggestions.append(
            "Paste a job description for keyword comparison."
        )

    if re.search(r"\S+@\S+\.\S+", resume_text):
        score += 5
    else:
        suggestions.append("Add a valid email address.")

    if re.search(r"\b\d{10}\b", resume_text):
        score += 5
    else:
        suggestions.append("Add a valid 10-digit phone number.")

    for section in [
        "education",
        "technical skills",
        "projects",
        "experience"
    ]:

        if section in resume:
            score += 5
        else:
            suggestions.append(
                f"Add a {section.capitalize()} section."
            )

    technical_skills = [
        "python", "java", "c++", "html", "css",
        "javascript", "mysql", "firebase", "git",
        "github", "flask", "django", "react",
        "machine learning", "sql", "api"
    ]

    found = [
        skill for skill in technical_skills
        if skill in resume
    ]

    score += min(len(found) * 2, 15)

    if len(found) < 5:
        suggestions.append(
            "Add relevant technical skills where applicable."
        )

    word_count = len(resume_text.split())

    if 250 <= word_count <= 800:
        score += 15
    else:
        score += 8

        if word_count < 250:
            suggestions.append(
                "Add more relevant project and experience details."
            )
        else:
            suggestions.append(
                "Keep your resume concise."
            )

    return min(score, 100), suggestions


# ==================================================
# AI RESUME GENERATION
# ==================================================

st.header("AI Resume Generation")

if st.button("Generate AI Resume Content"):

    if not name.strip():
        st.error("Please enter your name first.")

    elif not any([
        summary.strip(),
        skills.strip(),
        projects.strip(),
        experience.strip()
    ]):
        st.error("Enter resume information before using AI.")

    else:

        with st.spinner("Generating professional resume content..."):

            try:

                ai_result = generate_ai_resume(data)

                st.session_state["ai_result"] = ai_result

                st.success(
                    "AI resume content generated successfully!"
                )

            except Exception as error:

                st.error(f"AI generation failed: {error}")


# ==================================================
# DISPLAY EDITABLE AI CONTENT
# ==================================================

use_ai = False

if "ai_result" in st.session_state:

    st.subheader("Review and Edit AI-Generated Content")

    ai_result = st.session_state["ai_result"]

    ai_summary = st.text_area(
        "AI Professional Summary",
        value=ai_result["summary"],
        key="ai_summary"
    )

    ai_skills = st.text_area(
        "AI Technical Skills",
        value=ai_result["skills"],
        key="ai_skills"
    )

    ai_projects = st.text_area(
        "AI Projects",
        value=ai_result["projects"],
        key="ai_projects"
    )

    ai_experience = st.text_area(
        "AI Experience",
        value=ai_result["experience"],
        key="ai_experience"
    )

    use_ai = st.checkbox(
        "Use AI-generated content in my resume",
        value=True
    )


# ==================================================
# FINAL RESUME DATA
# ==================================================

final_data = data.copy()

if use_ai and "ai_result" in st.session_state:

    final_data["summary"] = ai_summary
    final_data["skills"] = ai_skills
    final_data["projects"] = ai_projects
    final_data["experience"] = ai_experience

resume_text = build_resume_text(final_data)

word_count = len(resume_text.split())


# ==================================================
# PDF GENERATION
# ==================================================

def create_resume_pdf(d, selected_template):

    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=38,
        leftMargin=38,
        topMargin=28,
        bottomMargin=28
    )

    styles = getSampleStyleSheet()

    main_color = (
        colors.black
        if selected_template == "ATS Simple Template"
        else colors.HexColor("#1F4E79")
    )

    name_style = ParagraphStyle(
        "NameStyle",
        parent=styles["Title"],
        fontSize=21,
        alignment=1,
        textColor=main_color,
        spaceAfter=4
    )

    role_style = ParagraphStyle(
        "RoleStyle",
        parent=styles["Normal"],
        fontSize=10.5,
        alignment=1,
        spaceAfter=4
    )

    contact_style = ParagraphStyle(
        "ContactStyle",
        parent=styles["Normal"],
        fontSize=9,
        alignment=1,
        leading=12,
        spaceAfter=10
    )

    heading_style = ParagraphStyle(
        "HeadingStyle",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=main_color,
        spaceBefore=10,
        spaceAfter=3
    )

    normal_style = ParagraphStyle(
        "NormalStyle",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=14,
        spaceAfter=5
    )

    white_heading = ParagraphStyle(
        "WhiteHeading",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=colors.white,
        spaceBefore=8,
        spaceAfter=4
    )

    white_text = ParagraphStyle(
        "WhiteText",
        parent=styles["Normal"],
        fontSize=8.8,
        leading=12,
        textColor=colors.white
    )

    story = []

    story.append(
        Paragraph(safe(d["name"].upper()), name_style)
    )

    story.append(
        Paragraph(safe(d["role"]), role_style)
    )

    story.append(
        Paragraph(
            f"{safe(d['email'])} | {safe(d['phone'])}<br/>"
            f"{safe(d['linkedin'])} | {safe(d['github'])}",
            contact_style
        )
    )

    story.append(
        HRFlowable(
            width="100%",
            thickness=1,
            color=main_color
        )
    )

    story.append(Spacer(1, 8))

    education_data = [
        [
            Paragraph("<b>Examination</b>", normal_style),
            Paragraph("<b>University / School</b>", normal_style),
            Paragraph("<b>Year</b>", normal_style),
            Paragraph("<b>CPI / %</b>", normal_style)
        ],
        [
            Paragraph(safe(d["degree"]), normal_style),
            Paragraph(safe(d["college"]), normal_style),
            Paragraph(safe(d["degree_year"]), normal_style),
            Paragraph(safe(d["cgpa"]), normal_style)
        ],
        [
            Paragraph("XII", normal_style),
            Paragraph(safe(d["school12"]), normal_style),
            Paragraph(safe(d["year12"]), normal_style),
            Paragraph(safe(d["percent12"]), normal_style)
        ],
        [
            Paragraph("X", normal_style),
            Paragraph(safe(d["school10"]), normal_style),
            Paragraph(safe(d["year10"]), normal_style),
            Paragraph(safe(d["percent10"]), normal_style)
        ]
    ]

    education_table = Table(
        education_data,
        colWidths=[145, 190, 65, 65]
    )

    education_table.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.black)
        ])
    )

    if selected_template == "Two Column Professional Template":

        left_content = [
            Paragraph("CONTACT", white_heading),
            Paragraph(
                f"Email: {safe(d['email'])}<br/>"
                f"Phone: {safe(d['phone'])}<br/>"
                f"LinkedIn: {safe(d['linkedin'])}<br/>"
                f"GitHub: {safe(d['github'])}",
                white_text
            ),
            Paragraph("SKILLS", white_heading),
            Paragraph(make_bullets(d["skills"]) or "N/A", white_text),
            Paragraph("CERTIFICATIONS", white_heading),
            Paragraph(make_bullets(d["certifications"]) or "N/A", white_text),
            Paragraph("ACHIEVEMENTS", white_heading),
            Paragraph(make_bullets(d["achievements"]) or "N/A", white_text)
        ]

        right_content = []

        sections = [
            ("PROFESSIONAL SUMMARY", safe(d["summary"])),
            ("EDUCATION", None),
            ("PROJECTS", make_bullets(d["projects"])),
            ("INTERNSHIP / EXPERIENCE", make_bullets(d["experience"]))
        ]

        for title, content in sections:

            right_content.append(
                Paragraph(title, heading_style)
            )

            right_content.append(
                HRFlowable(
                    width="100%",
                    thickness=0.5,
                    color=colors.grey
                )
            )

            right_content.append(Spacer(1, 4))

            if title == "EDUCATION":
                right_content.append(education_table)

            elif content:
                right_content.append(
                    Paragraph(content, normal_style)
                )

            right_content.append(Spacer(1, 7))

        main_table = Table(
            [[left_content, right_content]],
            colWidths=[155, 365]
        )

        main_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (0, 0), colors.HexColor("#1F4E79")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (0, 0), 10),
                ("RIGHTPADDING", (0, 0), (0, 0), 10),
                ("TOPPADDING", (0, 0), (0, 0), 10),
                ("BOTTOMPADDING", (0, 0), (0, 0), 10),
                ("LEFTPADDING", (1, 0), (1, 0), 14)
            ])
        )

        story.append(main_table)

    else:

        sections = [
            ("PROFESSIONAL SUMMARY", safe(d["summary"])),
            ("EDUCATION", None),
            ("TECHNICAL SKILLS", make_bullets(d["skills"])),
            ("PROJECTS", make_bullets(d["projects"])),
            ("INTERNSHIP / EXPERIENCE", make_bullets(d["experience"])),
            ("CERTIFICATIONS", make_bullets(d["certifications"])),
            ("ACHIEVEMENTS", make_bullets(d["achievements"]))
        ]

        for title, content in sections:

            if title != "EDUCATION" and not content:
                continue

            story.append(
                Paragraph(title, heading_style)
            )

            story.append(
                HRFlowable(
                    width="100%",
                    thickness=0.5,
                    color=colors.grey
                )
            )

            story.append(Spacer(1, 4))

            if title == "EDUCATION":
                story.append(education_table)

            else:
                story.append(
                    Paragraph(content, normal_style)
                )

            story.append(Spacer(1, 7))

    doc.build(story)

    buffer.seek(0)

    return buffer.getvalue()


# ==================================================
# PORTFOLIO GENERATION
# ==================================================

def generate_portfolio(d):

    name = html.escape(str(d.get("name") or "Your Name"))
    role = html.escape(str(d.get("role") or "Professional"))
    summary = html.escape(str(d.get("summary") or ""))
    summary = summary.replace("\n", "<br>")

    def link(label, value):

        url = safe_url(value)

        if not url:
            return ""

        return (
            f'<a href="{html.escape(url, quote=True)}" '
            f'target="_blank" rel="noopener noreferrer">{label}</a>'
        )

    email = str(d.get("email") or "").strip()

    email_link = ""

    if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        email_link = (
            f'<a href="mailto:{html.escape(email, quote=True)}">'
            f'{html.escape(email)}</a>'
        )

    github_link = link("GitHub", d.get("github"))
    linkedin_link = link("LinkedIn", d.get("linkedin"))

    skills_html = "".join(
        f"<li>{html.escape(item)}</li>"
        for item in str(d.get("skills") or "").splitlines()
        if item.strip()
    )

    projects_html = "".join(
        f"<article class='item'><p>{html.escape(item.strip())}</p></article>"
        for item in str(d.get("projects") or "").splitlines()
        if item.strip()
    )

    experience_html = "".join(
        f"<li>{html.escape(item.strip())}</li>"
        for item in str(d.get("experience") or "").splitlines()
        if item.strip()
    )

    certification_html = "".join(
        f"<li>{html.escape(item.strip())}</li>"
        for item in str(d.get("certifications") or "").splitlines()
        if item.strip()
    )

    achievements_html = "".join(
        f"<li>{html.escape(item.strip())}</li>"
        for item in str(d.get("achievements") or "").splitlines()
        if item.strip()
    )

    education = f"""
    <h3>{html.escape(str(d.get('degree') or ''))}</h3>
    <p>{html.escape(str(d.get('college') or ''))}</p>
    <p>{html.escape(str(d.get('degree_year') or ''))}</p>
    <p>{'CGPA: ' + html.escape(str(d.get('cgpa'))) if d.get('cgpa') else ''}</p>
    """

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">

<title>{name} | Portfolio</title>

<style>

* {{
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}}

body {{
    font-family: Arial, sans-serif;
    background: #f4f7fb;
    color: #263445;
    line-height: 1.7;
}}

nav {{
    background: white;
    padding: 18px 8%;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
}}

nav strong {{
    font-size: 22px;
    color: #14213d;
}}

nav a {{
    text-decoration: none;
    margin-left: 18px;
    color: #263445;
}}

.hero {{
    background: linear-gradient(120deg, #14213d, #2563eb);
    color: white;
    padding: 90px 8%;
}}

.hero h1 {{
    font-size: 48px;
    margin-bottom: 10px;
}}

.hero h2 {{
    color: #dbeafe;
    font-weight: normal;
    margin-bottom: 18px;
}}

.hero p {{
    max-width: 700px;
}}

.social {{
    margin-top: 25px;
}}

.social a {{
    color: white;
    border: 1px solid white;
    padding: 9px 15px;
    border-radius: 5px;
    margin-right: 10px;
    text-decoration: none;
}}

main {{
    max-width: 1050px;
    margin: 35px auto;
    padding: 0 20px;
}}

section {{
    background: white;
    margin-bottom: 25px;
    padding: 30px;
    border-radius: 12px;
    box-shadow: 0 4px 18px rgba(0,0,0,0.04);
}}

section h2 {{
    color: #14213d;
    margin-bottom: 18px;
    border-bottom: 2px solid #e7edf7;
    padding-bottom: 10px;
}}

.item {{
    border-left: 3px solid #2563eb;
    padding: 10px 18px;
    margin-bottom: 15px;
}}

li {{
    margin: 8px 0 8px 20px;
}}

footer {{
    text-align: center;
    padding: 25px;
    color: #64748b;
}}

@media(max-width:600px) {{
    .hero h1 {{
        font-size: 34px;
    }}

    nav {{
        gap: 12px;
    }}

    nav a {{
        margin-left: 0;
        margin-right: 10px;
    }}
}}

</style>
</head>

<body>

<nav>
    <strong>{name}</strong>

    <div>
        <a href="#about">About</a>
        <a href="#education">Education</a>
        <a href="#skills">Skills</a>
        <a href="#projects">Projects</a>
        <a href="#contact">Contact</a>
    </div>
</nav>

<header class="hero">

    <h1>{name}</h1>

    <h2>{role}</h2>

    <p>{summary or "Welcome to my professional portfolio."}</p>

    <div class="social">
        {email_link}
        {linkedin_link}
        {github_link}
    </div>

</header>

<main>

<section id="about">
    <h2>About Me</h2>
    <p>{summary or "Professional summary not provided."}</p>
</section>

<section id="education">
    <h2>Education</h2>
    {education}
</section>

<section id="skills">
    <h2>Technical Skills</h2>
    <ul>{skills_html or "<li>Skills not provided.</li>"}</ul>
</section>

<section id="projects">
    <h2>Projects</h2>
    {projects_html or "<p>No projects provided.</p>"}
</section>

<section id="experience">
    <h2>Internship & Experience</h2>
    <ul>{experience_html or "<li>Not provided.</li>"}</ul>
</section>

<section id="certifications">
    <h2>Certifications</h2>
    <ul>{certification_html or "<li>Not provided.</li>"}</ul>
</section>

<section id="achievements">
    <h2>Achievements</h2>
    <ul>{achievements_html or "<li>Not provided.</li>"}</ul>
</section>

<section id="contact">
    <h2>Contact</h2>
    <p>{email_link}</p>
    <p>{html.escape(str(d.get('phone') or ''))}</p>
    <p>{linkedin_link}</p>
    <p>{github_link}</p>
</section>

</main>

<footer>
    © {name} | Professional Portfolio
</footer>

</body>
</html>
"""


# ==================================================
# RESUME LENGTH
# ==================================================

if word_count > 650:

    st.warning(
        "Resume may cover two pages. Consider the two-column template."
    )

elif word_count > 450:

    st.info("Resume is lengthy. Consider a two-column layout.")

else:

    st.success("Resume length is suitable.")


# ==================================================
# MAIN ACTIONS
# ==================================================

st.header("Generate Your Documents")

col1, col2, col3 = st.columns(3)


with col1:

    if st.button("Check ATS Score", use_container_width=True):

        score, suggestions = ats_score(
            resume_text,
            job_description
        )

        st.session_state["ats_score"] = score
        st.session_state["ats_suggestions"] = suggestions


with col2:

    if st.button("AI ATS Review", use_container_width=True):

        if not job_description.strip():

            st.warning("Please enter a job description first.")

        else:

            with st.spinner("Reviewing your resume..."):

                try:

                    review = generate_ai_ats_review(
                        resume_text,
                        job_description
                    )

                    st.session_state["ats_review"] = review

                except Exception as error:

                    st.error(f"AI ATS Review failed: {error}")


with col3:

    if st.button("Prepare Resume PDF", use_container_width=True):

        if not name.strip():

            st.error("Please enter your name.")

        else:

            try:

                pdf_bytes = create_resume_pdf(
                    final_data,
                    template
                )

                st.session_state["resume_pdf"] = pdf_bytes

                st.success("Resume PDF prepared successfully.")

            except Exception as error:

                st.error(f"PDF generation failed: {error}")


# ==================================================
# DISPLAY ATS SCORE
# ==================================================

if "ats_score" in st.session_state:

    st.subheader("ATS Analysis")

    score = st.session_state["ats_score"]

    st.progress(score / 100)

    st.success(f"Estimated ATS Score: {score}%")

    st.caption(
        "This is a keyword-based estimate, not an official ATS result."
    )

    for index, suggestion in enumerate(
        st.session_state["ats_suggestions"],
        1
    ):

        st.write(f"{index}. {suggestion}")


# ==================================================
# DOWNLOAD RESUME
# ==================================================

if "resume_pdf" in st.session_state:

    st.download_button(
        label="Download Resume PDF",
        data=st.session_state["resume_pdf"],
        file_name="Professional_Resume.pdf",
        mime="application/pdf",
        use_container_width=True
    )


# ==================================================
# SHOW AI ATS REVIEW
# ==================================================

if "ats_review" in st.session_state:

    st.subheader("AI ATS Review")

    st.markdown(st.session_state["ats_review"])


# ==================================================
# PORTFOLIO WEBSITE
# ==================================================

st.header("Portfolio Website")

st.caption(
    "Generate a standalone portfolio website using your resume information."
)

if st.button("Generate Portfolio Website", type="primary"):

    if not name.strip():

        st.error("Please enter your name first.")

    else:

        try:

            portfolio_html = generate_portfolio(final_data)

            st.session_state["portfolio_html"] = portfolio_html

            st.success("Portfolio generated successfully!")

        except Exception as error:

            st.error(f"Portfolio generation failed: {error}")


# ==================================================
# PORTFOLIO PREVIEW AND DOWNLOAD
# ==================================================

if "portfolio_html" in st.session_state:

    st.subheader("Portfolio Preview")

    st.components.v1.html(
        st.session_state["portfolio_html"],
        height=750,
        scrolling=True
    )

    st.download_button(
        label="Download Portfolio Website",
        data=st.session_state["portfolio_html"],
        file_name="portfolio.html",
        mime="text/html",
        use_container_width=True
    )
