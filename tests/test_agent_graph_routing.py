from agent.graph import route_after_pre_filter


def test_route_after_pre_filter_continues_when_jobs_exist():
    state = {"pre_filtered_jobs": [{"title": "Python Developer"}]}

    assert route_after_pre_filter(state) == "continue"


def test_route_after_pre_filter_skips_when_no_jobs_exist():
    state = {"pre_filtered_jobs": []}

    assert route_after_pre_filter(state) == "skip_to_hr_drip"


def test_route_after_pre_filter_skips_when_field_is_missing():
    assert route_after_pre_filter({}) == "skip_to_hr_drip"
