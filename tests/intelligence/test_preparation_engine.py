from intelligence.preparation_engine import generate_skill_preparation
from intelligence.preparation_engine import generate_technical_topics
from intelligence.preparation_engine import generate_project_recommendations
from intelligence.preparation_engine import generate_resume_recommendations
from intelligence.preparation_engine import generate_interview_recommendations
from intelligence.preparation_engine import determine_preparation_priority
from intelligence.preparation_engine import generate_preparation_plan




def test_generate_skill_preparation_with_missing_skills():
    missing_skills = ["Python", "Machine Learning", "SQL"]

    recommendations = generate_skill_preparation(missing_skills)

    assert len(recommendations) == 3
    assert "Learn or revise Python" in recommendations
    assert "Learn or revise Machine Learning" in recommendations
    assert "Learn or revise SQL" in recommendations


def test_generate_skill_preparation_with_empty_skills():
    recommendations = generate_skill_preparation([])

    assert "Your skills align well with the job requirements." in recommendations
    assert "Revise your existing technical skills before the interview." in recommendations


def test_generate_skill_preparation_with_single_skill():
    recommendations = generate_skill_preparation(["Python"])

    assert recommendations == ["Learn or revise Python"]


def test_generate_skill_preparation_preserves_skill_names():
    skills = ["C++", "Embedded Systems", "Verilog"]

    recommendations = generate_skill_preparation(skills)

    assert "Learn or revise C++" in recommendations
    assert "Learn or revise Embedded Systems" in recommendations
    assert "Learn or revise Verilog" in recommendations


def test_generate_technical_topics_for_known_skills():
    topics = generate_technical_topics(
        ["Python", "Machine Learning", "SQL"]
    )

    assert "Python fundamentals" in topics
    assert "Data structures" in topics
    assert "Supervised and unsupervised learning" in topics
    assert "SQL queries" in topics


def test_generate_technical_topics_for_embedded_skills():
    topics = generate_technical_topics(
        ["Embedded Systems", "Verilog"]
    )

    assert "Microcontrollers" in topics
    assert "Interrupts" in topics
    assert "Embedded C" in topics
    assert "Finite State Machines" in topics
    assert "RTL design" in topics


def test_generate_technical_topics_for_unknown_skill():
    topics = generate_technical_topics(["Docker"])

    assert "Review fundamentals of Docker" in topics


def test_generate_technical_topics_removes_duplicates():
    topics = generate_technical_topics(
        ["Python", "python", "PYTHON"]
    )

    assert topics.count("Python fundamentals") == 1
    assert topics.count("Data structures") == 1


def test_generate_technical_topics_with_empty_skills():
    topics = generate_technical_topics([])

    assert topics == []


def test_generate_project_recommendations_with_projects():
    projects = ["DocChat RAG", "IRS Controlled Wireless Power Transfer"]

    recommendations = generate_project_recommendations(projects)

    assert len(recommendations) == 2
    assert "Highlight DocChat RAG when discussing relevant experience" in recommendations
    assert (
        "Highlight IRS Controlled Wireless Power Transfer "
        "when discussing relevant experience"
    ) in recommendations


def test_generate_project_recommendations_with_empty_projects():
    recommendations = generate_project_recommendations([])

    assert "Review your project portfolio" in recommendations
    assert "Prepare at least one project explanation" in recommendations


def test_generate_project_recommendations_with_single_project():
    recommendations = generate_project_recommendations(["SugarSense"])

    assert recommendations == [
        "Highlight SugarSense when discussing relevant experience"
    ]



def test_generate_resume_recommendations_with_missing_skills():
    missing_skills = ["Python", "Machine Learning"]

    recommendations = generate_resume_recommendations(missing_skills)

    assert "Customize your resume summary for the target role" in recommendations
    assert "Highlight projects relevant to the job requirements" in recommendations
    assert "Emphasize skills that match the job description" in recommendations

    assert (
        "Add relevant experience or projects demonstrating Python if applicable"
        in recommendations
    )
    assert (
        "Add relevant experience or projects demonstrating Machine Learning if applicable"
        in recommendations
    )


def test_generate_resume_recommendations_with_empty_skills():
    recommendations = generate_resume_recommendations([])

    assert "Tailor your resume to emphasize the job's most relevant requirements" in recommendations
    assert "Quantify project achievements wherever possible" in recommendations
    assert "Highlight relevant technical experience" in recommendations


def test_generate_resume_recommendations_with_single_skill():
    recommendations = generate_resume_recommendations(["SQL"])

    assert len(recommendations) == 4
    assert (
        "Add relevant experience or projects demonstrating SQL if applicable"
        in recommendations
    )



def test_generate_interview_recommendations_with_missing_skills():
    missing_skills = ["Python", "Machine Learning"]

    recommendations = generate_interview_recommendations(missing_skills)

    assert "Prepare a clear self-introduction tailored to the role" in recommendations
    assert "Practice explaining your technical projects" in recommendations
    assert "Prepare examples demonstrating problem-solving abilities" in recommendations
    assert "Review common technical interview questions" in recommendations
    assert "Prepare behavioral interview answers using the STAR method" in recommendations

    assert "Prepare to answer interview questions related to Python" in recommendations
    assert (
        "Prepare to answer interview questions related to Machine Learning"
        in recommendations
    )


def test_generate_interview_recommendations_with_empty_skills():
    recommendations = generate_interview_recommendations([])

    assert len(recommendations) == 5
    assert "Prepare a clear self-introduction tailored to the role" in recommendations
    assert "Prepare behavioral interview answers using the STAR method" in recommendations


def test_generate_interview_recommendations_with_single_skill():
    recommendations = generate_interview_recommendations(["SQL"])

    assert len(recommendations) == 6
    assert "Prepare to answer interview questions related to SQL" in recommendations



def test_preparation_priority_with_no_missing_skills():
    assert determine_preparation_priority([]) == "Low"


def test_preparation_priority_with_one_missing_skill():
    assert determine_preparation_priority(["Python"]) == "Medium"


def test_preparation_priority_with_two_missing_skills():
    assert determine_preparation_priority(["Python", "SQL"]) == "Medium"


def test_preparation_priority_with_three_missing_skills():
    assert determine_preparation_priority(
        ["Python", "SQL", "Machine Learning"]
    ) == "High"


def test_preparation_priority_with_five_missing_skills():
    assert determine_preparation_priority(
        ["Python", "SQL", "ML", "DL", "NLP"]
    ) == "High"


def test_preparation_priority_with_six_missing_skills():
    assert determine_preparation_priority(
        ["Python", "SQL", "ML", "DL", "NLP", "Docker"]
    ) == "Very High"


def test_generate_preparation_plan():
    missing_skills = ["Python", "Machine Learning", "SQL"]
    projects = ["DocChat RAG", "SugarSense"]

    plan = generate_preparation_plan(missing_skills, projects)

    assert isinstance(plan, dict)

    assert "Skills to Improve" in plan
    assert "Technical Topics to Revise" in plan
    assert "Projects to Highlight" in plan
    assert "Resume Improvements" in plan
    assert "Interview Preparation" in plan
    assert "Preparation Priority" in plan

    assert plan["Preparation Priority"] == "High"

    assert "Learn or revise Python" in plan["Skills to Improve"]
    assert "Learn or revise Machine Learning" in plan["Skills to Improve"]
    assert "Learn or revise SQL" in plan["Skills to Improve"]

    assert "Highlight DocChat RAG when discussing relevant experience" in plan["Projects to Highlight"]
    assert "Highlight SugarSense when discussing relevant experience" in plan["Projects to Highlight"]
