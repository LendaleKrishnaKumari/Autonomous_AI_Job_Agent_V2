from intelligence.application_strategy import (
    determine_application_decision,
    DECISION_APPLY,
    DECISION_REVIEW,
    DECISION_SKIP,
)


def test_decision_apply_for_high_score():
    assert determine_application_decision(90) == DECISION_APPLY


def test_decision_apply_at_boundary():
    assert determine_application_decision(70) == DECISION_APPLY


def test_decision_review_for_moderate_score():
    assert determine_application_decision(60) == DECISION_REVIEW


def test_decision_review_at_boundary():
    assert determine_application_decision(55) == DECISION_REVIEW


def test_decision_skip_for_low_score():
    assert determine_application_decision(40) == DECISION_SKIP


def test_decision_skip_below_review_threshold():
    assert determine_application_decision(54.99) == DECISION_SKIP



from intelligence.application_strategy import (
    determine_application_priority,
    PRIORITY_VERY_HIGH,
    PRIORITY_HIGH,
    PRIORITY_MEDIUM,
    PRIORITY_LOW,
)


def test_priority_very_high():
    assert determine_application_priority(90) == PRIORITY_VERY_HIGH


def test_priority_high():
    assert determine_application_priority(75) == PRIORITY_HIGH


def test_priority_medium():
    assert determine_application_priority(60) == PRIORITY_MEDIUM


def test_priority_low():
    assert determine_application_priority(40) == PRIORITY_LOW


def test_priority_boundary_85():
    assert determine_application_priority(85) == PRIORITY_VERY_HIGH


def test_priority_boundary_70():
    assert determine_application_priority(70) == PRIORITY_HIGH


def test_priority_boundary_55():
    assert determine_application_priority(55) == PRIORITY_MEDIUM



from intelligence.application_strategy import generate_recommended_actions


def test_recommended_actions_very_high_fit():
    actions = generate_recommended_actions(90)

    assert "Apply immediately" in actions
    assert "Tailor resume to the job description" in actions
    assert "Prepare for technical interview" in actions


def test_recommended_actions_high_fit():
    actions = generate_recommended_actions(75)

    assert "Tailor resume to the job description" in actions
    assert "Highlight relevant projects" in actions
    assert "Review required skills before applying" in actions


def test_recommended_actions_medium_fit():
    actions = generate_recommended_actions(60)

    assert "Analyze missing skills" in actions
    assert "Improve resume alignment" in actions
    assert "Review the job requirements before deciding" in actions


def test_recommended_actions_low_fit():
    actions = generate_recommended_actions(40)

    assert "Identify major skill gaps" in actions
    assert "Consider skipping this application" in actions
    assert "Focus on better-matching opportunities" in actions



from intelligence.application_strategy import generate_strategy_reason


def test_strategy_reason_very_high_fit():
    reason = generate_strategy_reason(90)
    assert "Excellent job match" in reason
    assert "highly recommended" in reason


def test_strategy_reason_high_fit():
    reason = generate_strategy_reason(75)
    assert "Good job match" in reason
    assert "Tailoring your resume" in reason


def test_strategy_reason_medium_fit():
    reason = generate_strategy_reason(60)
    assert "Moderate job match" in reason
    assert "skill gaps" in reason


def test_strategy_reason_low_fit():
    reason = generate_strategy_reason(40)
    assert "Low job match" in reason
    assert "Significant skill gaps" in reason



from intelligence.application_strategy import generate_application_strategy


def test_application_strategy_for_excellent_fit():
    strategy = generate_application_strategy(92)

    assert strategy["fit_score"] == 92
    assert strategy["decision"] == "Apply"
    assert strategy["priority"] == "Very High"
    assert "Apply immediately" in strategy["recommended_actions"]
    assert "Excellent job match" in strategy["reason"]


def test_application_strategy_for_good_fit():
    strategy = generate_application_strategy(75)

    assert strategy["decision"] == "Apply"
    assert strategy["priority"] == "High"
    assert "Highlight relevant projects" in strategy["recommended_actions"]
    assert "Good job match" in strategy["reason"]


def test_application_strategy_for_moderate_fit():
    strategy = generate_application_strategy(60)

    assert strategy["decision"] == "Review"
    assert strategy["priority"] == "Medium"
    assert "Analyze missing skills" in strategy["recommended_actions"]
    assert "Moderate job match" in strategy["reason"]


def test_application_strategy_for_low_fit():
    strategy = generate_application_strategy(40)

    assert strategy["decision"] == "Skip"
    assert strategy["priority"] == "Low"
    assert "Consider skipping this application" in strategy["recommended_actions"]
    assert "Low job match" in strategy["reason"]
