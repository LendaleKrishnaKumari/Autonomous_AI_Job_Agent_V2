from agent import email_sender


def configure_project_root(tmp_path, monkeypatch):
    agent_dir = tmp_path / "agent"
    agent_dir.mkdir(parents=True)

    monkeypatch.setattr(
        email_sender,
        "__file__",
        str(agent_dir / "email_sender.py"),
    )


def test_user_gets_own_resume(tmp_path, monkeypatch):
    configure_project_root(tmp_path, monkeypatch)

    resume_dir = tmp_path / "data" / "user_resumes" / "7"
    resume_dir.mkdir(parents=True)

    resume = resume_dir / "resume.pdf"
    resume.write_bytes(b"%PDF-user-7")

    monkeypatch.setattr(
        email_sender.db_manager,
        "fetch_one",
        lambda *args: {
            "resume_path": "data/user_resumes/7/resume.pdf"
        },
    )

    result = email_sender._get_resume_path(7)

    assert result == resume.resolve()
    assert result.is_file()


def test_missing_user_resume_fails_closed(tmp_path, monkeypatch):
    configure_project_root(tmp_path, monkeypatch)

    monkeypatch.setattr(
        email_sender.db_manager,
        "fetch_one",
        lambda *args: None,
    )

    assert email_sender._get_resume_path(7) is None


def test_user_cannot_use_another_users_resume(tmp_path, monkeypatch):
    configure_project_root(tmp_path, monkeypatch)

    other_dir = tmp_path / "data" / "user_resumes" / "8"
    other_dir.mkdir(parents=True)

    (other_dir / "resume.pdf").write_bytes(b"%PDF-user-8")

    monkeypatch.setattr(
        email_sender.db_manager,
        "fetch_one",
        lambda *args: {
            "resume_path": "data/user_resumes/8/resume.pdf"
        },
    )

    assert email_sender._get_resume_path(7) is None


def test_user_cannot_use_resume_outside_resume_directory(
    tmp_path, monkeypatch
):
    configure_project_root(tmp_path, monkeypatch)

    outside_dir = tmp_path / "data" / "other"
    outside_dir.mkdir(parents=True)

    (outside_dir / "resume.pdf").write_bytes(b"%PDF-other")

    monkeypatch.setattr(
        email_sender.db_manager,
        "fetch_one",
        lambda *args: {
            "resume_path": "data/other/resume.pdf"
        },
    )

    assert email_sender._get_resume_path(7) is None


def test_legacy_resume_path_is_preserved(monkeypatch, tmp_path):
    legacy_resume = tmp_path / "legacy_resume.pdf"
    legacy_resume.write_bytes(b"%PDF-legacy")

    monkeypatch.setattr(
        email_sender.settings,
        "RESUME_PATH",
        legacy_resume,
    )

    assert email_sender._get_resume_path(None) == legacy_resume
