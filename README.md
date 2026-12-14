# Autonomous AI Job Application Agent

An AI-powered job discovery and application assistance platform built using Python, LangGraph, Gemini AI, and SQLite.

The system collects job listings from multiple portals, evaluates their relevance to a candidate profile, identifies skill gaps, prepares application workflows, generates recruiter outreach drafts, and produces reports through a Flask dashboard.

## 1. Project Overview

The Autonomous AI Job Application Agent aims to simplify the job search process by combining job scraping, AI-based analysis, application preparation, and reporting in one workflow.

The agent uses a modular architecture in which individual workflow nodes handle different responsibilities. LangGraph coordinates these nodes and manages the overall execution flow.

### Key Features

- Multi-portal job collection.
- Job filtering and duplicate detection.
- AI-based job relevance scoring using Gemini.
- Candidate profile analysis.
- Job-fit and skill-gap analysis.
- Location eligibility analysis.
- Application strategy recommendations.
- Greenhouse and Lever application-page inspection.
- Application form field mapping.
- Recruiter contact discovery and management.
- Personalized application email drafting.
- HR follow-up email draft generation.
- SQLite-based persistent storage.
- Scheduled execution using APScheduler.
- Role-based Flask workspace with administrator and ordinary-user access.
- Job Explorer with keyword, source-portal and application-status filters.
- Job detail view with stored AI score evidence and a full job-description view.
- User-owned application preparation queue with duplicate protection; preparation does not submit externally.
- Application lifecycle tracking and status history.
- Email Workspace for reviewing personalized draft content and delivery status.
- Analytics and agent activity views backed by daily statistics and run history.
- Administrator-only logs and report management.
- Daily HTML reports and job trend analysis.

## 2. Technology Stack

| Component | Technologies |
|---|---|
| Programming Language | Python |
| AI / LLM | Google Gemini |
| Agent Framework | LangGraph |
| Job Scraping | Requests, BeautifulSoup4, Public JSON APIs |
| JavaScript Scraping | Playwright |
| Browser Automation | Playwright |
| Machine Learning | Python-based scoring and analysis modules |
| Database | SQLite |
| Dashboard | Flask, HTML |
| Scheduling | APScheduler |
| Testing | Pytest |
| Configuration | Python dotenv |

## 3. System Architecture

The application follows a modular, node-based workflow.

### Agent Workflow

1. Load previous execution memory.
2. Load the candidate profile and preferences.
3. Collect job listings from supported portals.
4. Pre-filter incomplete, irrelevant, senior-level, and duplicate jobs.
5. Route conditionally: continue to scoring when eligible jobs exist, or skip scoring when none remain.
6. Score jobs using the configured scoring engine.
7. Apply match-score and experience filters.
8. Classify application routes and prepare supported application pages for review.
9. Generate application and HR outreach drafts where prerequisites are met.
10. Save execution memory and generate reports.

When pre-filtering produces no eligible jobs, the graph skips scoring and application preparation and proceeds to the HR follow-up, memory, and reporting stages.

### Architecture Flow

```text
                START
                  |
             Load Memory
                  |
             Scrape Jobs
                  |
          Pre-Scoring Filter
                  |
             AI Scoring
                  |
           Post-Scoring Filter
                  |
          Application Workflow
                  |
           Email Drafting
                  |
            HR Follow-up
                  |
            Save Memory
                  |
             Reporting
                  |
                 END
```


## 4. Supported Job Sources

The project supports multiple job collection strategies:

### Public JSON API Scrapers
- RemoteOK
- Arbeitnow
- Remotive
- Youth4work

These scrapers consume publicly accessible job APIs and normalize the retrieved listings.

### Static HTML Scraper
- Uses Requests to retrieve HTML pages.
- Uses BeautifulSoup4 to parse job listings.
- Supports configurable CSS selectors.
- Resolves relative job URLs.

### JavaScript-Rendered HTML Scraper
- Uses Playwright with Chromium in headless mode.
- Supports dynamically rendered job listings.
- Supports configurable CSS selectors and wait conditions.

### Scraper Reliability

- Each scraper runs independently.
- Individual scraper failures are captured without stopping other scrapers.
- Job records are normalized into a common structure.
- Duplicate listings are removed using job hashes or URLs.

**Validation:** The project includes six scraper implementations:
- RemoteOK, Arbeitnow, and Remotive using their public JSON APIs.
- Youth4work using its public job-search API.
- Static HTML scraping using Requests and BeautifulSoup4.
- JavaScript-rendered scraping using Playwright.

Both HTML implementations were also live-tested against the Lever Demo job board, successfully extracting 10 listings each. Live compatibility with other portals depends on their HTML structure, accessibility, and terms of service.


## 5. AI Intelligence Modules

The intelligence layer provides candidate and job analysis capabilities.

| Module | Responsibility |
|---|---|
| Job Description Analyzer | Extracts skills and qualifications from job descriptions |
| Candidate Profile Analyzer | Loads and analyzes candidate information |
| Job Fit Analyzer | Evaluates candidate-job compatibility |
| Skill Gap Analyzer | Identifies missing or unmatched skills |
| Application Strategy | Recommends application priorities |
| Preparation Engine | Generates preparation recommendations |
| Location Eligibility Analyzer | Evaluates location compatibility |
| Decision Explainer | Explains job-related decisions |
| Application Lifecycle | Tracks application workflow states |
| HR Contact Discovery | Supports recruiter contact discovery |

## 6. Application Preparation

The application module currently supports inspection and preparation workflows for:

- Greenhouse
- Lever

It can inspect application pages, identify form fields, and map available fields against candidate profile information.

**Important:** Live application submission is not enabled. The system does not automatically submit applications. Incomplete or unsupported workflows are routed for manual review.

## 7. Email Workflow

The email workflow supports:

- Personalized application email generation.
- Recruiter outreach drafts.
- HR follow-up drafts.
- Email tracking.
- Configurable email safety settings.

Email sending is disabled by default. Generated drafts can be reviewed before any external communication.

## 8. Database

SQLite is used for persistent storage.

The database manages information related to:

- Jobs
- Applications
- Recruiter contacts
- Emails
- Agent execution runs
- Agent memory
- Application status history
- Daily statistics
- HR contacts
- HR follow-up records

The database is initialized and managed through the database management module.

## 9. Installation and Setup

### Prerequisites

- Python 3.10 or later
- Git
- Internet connection
- Google Gemini API key (for AI-based scoring)

### Step 1: Clone the Repository

```bash
git clone https://github.com/LendaleKrishnaKumari/Autonomous_AI_Job_Application_Agent.git
cd Autonomous_AI_Job_Application_Agent
```

The repository is hosted on GitHub.

### Step 2: Create a Virtual Environment

Windows:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

### Step 3: Install Dependencies

```powershell
pip install -r requirements.txt
```

### Step 4: Install Playwright Browser

```powershell
python -m playwright install chromium
```

### Step 5: Configure Environment Variables

Copy the template:

```powershell
Copy-Item .env.template .env
```

Update `.env` with the required configuration.

## 10. Environment Configuration

The following variables are available in `.env.template`:

The HTML_JOB_LISTING_URL and PLAYWRIGHT_JOB_LISTING_URL
variables are optional. Leave them empty to disable the
respective scrapers.

HTML_JOB_SELECTORS and PLAYWRIGHT_JOB_SELECTORS accept
JSON objects containing CSS selectors for the target portal.
Configure these selectors according to the portal's HTML
structure. Leave them empty to use the scraper defaults.

| HTML_JOB_SELECTORS | JSON CSS selectors for the static HTML portal |
| PLAYWRIGHT_JOB_SELECTORS | JSON CSS selectors for the Playwright portal |

| Variable | Purpose |
|---|---|
| GEMINI_API_KEY | Google Gemini API key |
| GMAIL_ADDRESS | Gmail account used for email workflows |
| GMAIL_APP_PASSWORD | Gmail app password |
| REPORT_RECIPIENT_EMAIL | Recipient address for daily HTML reports |
| JOB_KEYWORDS | Job search keywords |
| JOB_LOCATION | Preferred job location |
| JOB_TYPE | Preferred employment type |
| MAX_APPLY_PER_DAY | Daily application limit configuration |
| MIN_RELEVANCE_SCORE | Minimum relevance threshold |
| DRY_RUN | Enables or disables dry-run mode |
| ENABLE_APPLICATION_PREPARATION | Enables application-page preparation |
| SCHEDULE_TIME | Scheduled execution time |
| TIMEZONE | Scheduler timezone |
| MAX_EMAILS_PER_DAY | Maximum number of emails allowed per day |
| EMAIL_DELAY_SECONDS | Delay between email operations |
| ENABLE_EMAIL_SENDING | Controls external email sending |
| ENABLE_REPORT_EMAIL | Controls automatic daily report email delivery |
| HTML_JOB_LISTING_URL | Optional static HTML job portal listing URL |
| PLAYWRIGHT_JOB_LISTING_URL | Optional JavaScript-rendered job portal listing URL |
| SUPABASE_URL | Supabase project URL |
| SUPABASE_SECRET_KEY | Supabase server-side secret key (keep private) |
| RESTORE_DATABASE_FROM_SUPABASE | Enables database restoration during application startup |


Report email delivery is disabled by default. Configure the required Gmail credentials and recipient address before enabling it.

Keep `.env` private. Never commit API keys, passwords, or personal credentials to GitHub.

## 11. Running the Project

### Run the Agent in Dry-Run Mode

```powershell
python main.py --run-now --dry-run
```

Dry-run mode is recommended for testing the workflow without performing live application submissions or external email sending.

### Run the Scheduled Agent

```powershell
python main.py
```

The scheduler uses the configured execution time and timezone.

### Run the Dashboard

```powershell
python dashboard/app.py
```

Open the local Flask address displayed in the terminal to access the dashboard.

## 12. Testing

The project uses Pytest for unit, integration, and workflow testing.

Run the complete test suite:

```powershell
python -m pytest -v
```

Run tests for a specific module:

```powershell
python -m pytest tests/test_job_filter.py -v
```

The latest full test run reported by the project owner completed with:

**762 passed, 0 failed** (latest verified full-suite run, December 3, 2026).

The test suite includes unit tests, integration tests,
scraper tests, intelligence module tests, authentication and
multi-user ownership tests, dashboard tests, and workflow tests.

Re-run the suite in the target environment after installing
requirements to verify the current working copy.

## 13. Project Structure

```text
Autonomous_AI_Job_Application_Agent/
|
|-- agent/
|   |-- nodes/
|   |   |-- application_nodes.py
|   |   |-- email_nodes.py
|   |   |-- filter_nodes.py
|   |   |-- hr_drip_nodes.py
|   |   |-- memory_nodes.py
|   |   |-- pre_filter_nodes.py
|   |   |-- report_nodes.py
|   |   |-- scoring_nodes.py
|   |   |-- scraper_nodes.py
|   |-- email_sender.py
|   |-- graph.py
|   |-- report_email_sender.py
|   |-- runner.py
|   |-- scheduler.py
|   |-- state.py
|
|-- application/
|-- candidate/
|   |-- profile.json
|-- config/
|-- dashboard/
|   |-- app.py
|   |-- templates/
|   |   |-- dashboard.html
|   |   |-- login.html
|   |   |-- register.html
|-- database/
|   |-- db_manager.py
|-- intelligence/
|-- scoring/
|-- scrapers/
|-- scripts/
|   |-- inspect_db.py
|-- tests/
|   |-- Unit, integration, workflow and intelligence tests
|-- tools/
|-- data/                  # Runtime database and application data
|-- logs/                  # Runtime logs
|-- reports/               # Generated HTML and JSON reports
|
|-- main.py
|-- requirements.txt
|-- .env.template
|-- .gitignore
|-- README.md

## 14. Current Implementation Limitations

The current implementation is a job application assistance prototype.

- Live application submission is disabled.
- Greenhouse and Lever adapters inspect and map application form fields but do not submit them.
- Unsupported application portals require manual handling.
- Email generation is implemented, but external email sending is disabled by default.
- Recruiter contact discovery does not guarantee that a discovered address belongs to an active mailbox.
- Automated inbox reply monitoring is not currently included.
- Scraper coverage and portal compatibility depend on the availability and structure of the source websites.

## 15. Future Enhancements

- Expand portal coverage and scraping strategies.
- Add additional application portal integrations.
- Improve application form automation with user approval.
- Integrate verified recruiter contact discovery providers.
- Add inbox reply monitoring.
- Improve dashboard analytics and visualizations.
- Add deployment and continuous integration workflows.
- Improve monitoring, logging, and error recovery.

## 16. Responsible Use

This project is intended to assist candidates with job discovery and application preparation.

Users should review job details and generated communications before taking action. Respect job portal terms of service, privacy requirements, and email communication policies. Avoid unsolicited bulk outreach.

Always test using dry-run mode before enabling any external action.

## 17. Project Status

**Development status:** Feature implementation and integration testing completed for the current development milestone. Final assignment compliance review and submission documentation are in progress.

## 18. Screenshots

### Dashboard Overview
![Dashboard Overview](dashboard_screenshot.png)

### Job Listings
![Jobs Page](jobs_page.png)

### Email Drafts
![Emails Page](emails_page.png)

### Execution Logs
![Logs Page](logs_page.png)

### Generated Reports
![Reports Page](reports_page.png)

### Application Tracking
![Applications Page](applications_page.png)



## 19. Legacy Deployment Reference

**Important for Workspace V2:** The Render and Supabase details in this section describe the previously deployed environment. The current Workspace V2 working copy has not been deployed and has no Git remote configured. Do not treat the legacy hosted dashboard or database as the live deployment of this V2 workspace.

The earlier Flask monitoring dashboard was deployed using Render.

### Live Application

- **Platform:** Render
- **Service:** autonomous-ai-job-agent
- **Deployment Type:** Free Web Service
- **Python Version:** 3.13.17
- **Branch:** main

**Live Dashboard:** https://autonomous-ai-job-agent-j70e.onrender.com/

**Health Check:** https://autonomous-ai-job-agent-j70e.onrender.com/health

### Deployment Configuration

Build Command: `pip install -r requirements.txt`

Start Command: `gunicorn dashboard.app:app --workers 1 --threads 2 --timeout 120 --bind 0.0.0.0:$PORT`

### Hosted Dashboard Modules

- Overview and execution performance
- Stored jobs
- Application email records and HR follow-up drafts
- Recent execution logs
- Daily reports
- Application lifecycle management

### Free-Tier Limitations

- The free Render instance spins down after inactivity.
- The first request after inactivity may take approximately 50 seconds or longer.
- The free instance does not include persistent disks. SQLite data and generated files may be lost after restarts or redeployments.
- The hosted dashboard uses a separate database from the local development environment.
- The complete job-processing workflow remains in the local development environment.

## 20. Legacy Database Backup and Restoration

This section documents the Supabase backup and restoration setup for the earlier Render deployment. It is not an instruction to upload or restore the current Workspace V2 database. Do not run these commands against V2 unless its deployment and database migration plan has been explicitly approved.

### Backup Architecture

- The local SQLite database is backed up using Python's SQLite backup API.
- The backup utility validates database integrity and required database tables.
- Validated snapshots are uploaded to a private Supabase Storage bucket.
- Existing snapshots are updated using the upload upsert operation.
- Render restores the database snapshot during application startup when restoration is enabled.

### Create and Upload a Database Backup

Run the following command from the project root:

```powershell
python -m tools.backup_and_upload_database
```

The utility:
1. Creates a consistent SQLite database snapshot.
2. Validates database integrity and required tables.
3. Uploads the snapshot to Supabase Storage.
4. Reports the upload status and SHA256 checksum.

### Environment Variables

Configure the following variables in the deployment environment:

- `SUPABASE_URL`
- `SUPABASE_SECRET_KEY`
- `RESTORE_DATABASE_FROM_SUPABASE=true`

Never expose or commit Supabase credentials.

### Render Database Restoration

When the Render service starts, the application checks the restoration configuration and downloads the latest database snapshot from Supabase Storage.

The downloaded database is validated before replacing the hosted SQLite database.

After uploading a new snapshot, restart the Render service to load the updated database.

### Storage and Deployment Considerations

- Supabase Storage provides persistent snapshot storage.
- Render Free Web Services do not provide persistent local disks.
- The hosted dashboard displays the latest successfully restored snapshot.
- Local database changes are not automatically synchronized with the hosted database.
- Regular backups are recommended to preserve updated job and application records.

## Candidate Workspace UI update

The dashboard now includes an account-specific **My Profile & Preferences** page. A signed-in user can save candidate details, skills, preferred roles and locations, work mode, employment type, minimum AI match score, and upload/replace a PDF resume (maximum 5 MB). Resume files are stored under `data/user_resumes/<user_id>/` and are served only through an authenticated, owner-scoped download route.

The Job Explorer now supports additional location, employment-type, and minimum AI-score filters alongside keyword, source, and application-status filters. These filters operate on the already collected job database; they do not independently fetch new jobs from external portals. New listings still enter through the configured scraper/agent pipeline.

To access these features, sign in and open **My Profile & Preferences** or **Job Explorer**. Resume upload accepts PDF files only. Preparing an application remains a local review/tracking action and does not submit forms on external job portals or send emails.
