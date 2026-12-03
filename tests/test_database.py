
"""
Database initialization and CRUD tests.

Tests:
- Database schema
- Job CRUD
- Duplicate job protection
- Application tracking
- Run tracking
- Persistent memory
"""

from database.db_manager import (
    init_db,
    fetch_all,
    insert_job,
    get_job_by_hash,
    get_all_jobs,
    execute_query,
    create_application,
    update_application_status,
    get_application_by_job_id,
    start_run,
    finish_run,
    get_latest_run,
    set_memory,
    get_memory,
    get_all_memory,
    delete_memory,
)


def test_database():
    print("=" * 50)
    print("DATABASE TEST")
    print("=" * 50)

    init_db()

    # ----------------------------------------------
    # TABLE VALIDATION
    # ----------------------------------------------

    rows = fetch_all("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
    """)

    tables = [row["name"] for row in rows]

    expected_tables = [
        "jobs",
        "applications",
        "contacts",
        "emails",
        "runs",
        "agent_memory",
    ]

    for table in expected_tables:
        assert table in tables, f"Missing table: {table}"
        print(f"[PASS] Table: {table}")

    # ----------------------------------------------
    # CLEANUP PREVIOUS TEST DATA
    # ----------------------------------------------

    execute_query(
        "DELETE FROM jobs WHERE job_hash = ?",
        ("test_hash_001",)
    )

    delete_memory("test_memory_key")

    # ----------------------------------------------
    # JOB INSERTION
    # ----------------------------------------------

    test_job = {
        "job_hash": "test_hash_001",
        "title": "Junior AI Engineer",
        "company": "Test Company",
        "location": "Hyderabad",
        "job_url": "https://example.com/test-job",
        "source": "test",
        "description": "Entry-level AI engineering position",
        "employment_type": "Full-time",
        "salary": "Not specified",
    }

    job_id = insert_job(test_job)

    assert job_id is not None
    print("[PASS] Job insertion")

    # ----------------------------------------------
    # JOB RETRIEVAL
    # ----------------------------------------------

    retrieved_job = get_job_by_hash("test_hash_001")

    assert retrieved_job is not None
    assert retrieved_job["title"] == "Junior AI Engineer"
    assert retrieved_job["company"] == "Test Company"

    print("[PASS] Job retrieval by hash")

    # ----------------------------------------------
    # DUPLICATE JOB PROTECTION
    # ----------------------------------------------

    duplicate_id = insert_job(test_job)

    assert duplicate_id is None
    print("[PASS] Duplicate job protection")

    # ----------------------------------------------
    # RETRIEVE ALL JOBS
    # ----------------------------------------------

    all_jobs = get_all_jobs()

    assert any(
        job["job_hash"] == "test_hash_001"
        for job in all_jobs
    )

    print("[PASS] Retrieve all jobs")

    # ----------------------------------------------
    # APPLICATION TRACKING
    # ----------------------------------------------

    application_id = create_application(
        job_id,
        status="pending",
        method="manual",
        notes="Database test application"
    )

    assert application_id is not None
    print("[PASS] Application creation")

    # Test duplicate application prevention
    duplicate_application = create_application(
        job_id,
        status="pending"
    )

    assert duplicate_application is None
    print("[PASS] Duplicate application prevention")

    # Retrieve application
    application = get_application_by_job_id(job_id)

    assert application is not None
    assert application["status"] == "pending"

    print("[PASS] Application retrieval")

    # Update application status
    update_application_status(
        job_id,
        status="reviewed",
        notes="Status updated during test"
    )

    updated_application = get_application_by_job_id(job_id)

    assert updated_application["status"] == "reviewed"
    assert updated_application["notes"] == "Status updated during test"

    print("[PASS] Application status update")

    # ----------------------------------------------
    # RUN TRACKING
    # ----------------------------------------------

    run_id = start_run()

    assert run_id is not None
    print("[PASS] Agent run creation")

    finish_run(
        run_id,
        status="completed",
        jobs_scraped=10,
        jobs_filtered=5,
        jobs_scored=5,
        applications_attempted=0,
        emails_sent=0,
    )

    run = get_latest_run()

    assert run is not None
    assert run["id"] == run_id
    assert run["status"] == "completed"
    assert run["jobs_scraped"] == 10
    assert run["jobs_filtered"] == 5
    assert run["jobs_scored"] == 5

    print("[PASS] Agent run completion and retrieval")

    # ----------------------------------------------
    # PERSISTENT MEMORY
    # ----------------------------------------------

    set_memory("test_memory_key", "test_memory_value")

    memory_value = get_memory("test_memory_key")

    assert memory_value == "test_memory_value"
    print("[PASS] Persistent memory save and retrieval")

    # Test memory update
    set_memory("test_memory_key", "updated_memory_value")

    updated_memory = get_memory("test_memory_key")

    assert updated_memory == "updated_memory_value"
    print("[PASS] Persistent memory update")

    # Test retrieving all memories
    all_memories = get_all_memory()

    assert any(
        memory["memory_key"] == "test_memory_key"
        for memory in all_memories
    )

    print("[PASS] Retrieve all memories")

    # ----------------------------------------------
    # CLEANUP TEST DATA
    # ----------------------------------------------

    delete_memory("test_memory_key")

    execute_query(
        "DELETE FROM runs WHERE id = ?",
        (run_id,)
    )

    execute_query(
        "DELETE FROM jobs WHERE job_hash = ?",
        ("test_hash_001",)
    )

    print("[PASS] Test data cleanup")

    # ----------------------------------------------
    # FINAL RESULT
    # ----------------------------------------------

    print("\nAll database tests passed!")


if __name__ == "__main__":
    test_database()
