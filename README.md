# Afrah Studio AI V7.0

Architecture and Interior Design Business Assistant.

## Features

- AI image generation
- Photograph-based AI design editing
- Before and after comparison
- Multiple design variations
- Project creation and saving
- Guided client briefing
- Materials and supplier management
- AED budget estimation
- Essential, Premium and Luxury packages
- Design quotations and proposals
- PDF printing
- Furniture planning
- Conceptual 2D and 3D layouts
- AI Design Director
- Style matching and design critique
- Client approval workflow
- Invoices and payment tracking
- Scope change detection
- Project backups
- Local room classification
- Optional PostgreSQL team workspace

## Local installation

Use Python 3.12.

Run these commands in the project folder.

    py -3.12 -m pip install -r requirements.txt

    py -3.12 app.py

Open http://127.0.0.1:5090

## Local model training

Install the optional machine learning dependencies.

    py -3.12 -m pip install numpy scikit-learn joblib

Train the classification models.

    py -3.12 app.py --train

Keep labelled room images in data, dataset,
House_Room_Dataset or archive.zip.

Only load trusted local joblib files.

## Vercel deployment

Keep app.py, requirements.txt, README.md and .gitignore
in the repository root.

Connect the GitHub repository to Vercel.

Select Flask auto-detection and Python runtime.

Set server environment variables as required.

POLLINATIONS_API_KEY
    Private Pollinations API key.

OPENAI_API_KEY
    Optional alternative image-generation key.

AFRAH_PASSWORD
    Administrator password with at least 12 characters.

FLASK_SECRET_KEY
    A stable random server secret of at least 32 characters.

DATABASE_URL
    PostgreSQL connection string for shared storage.

AFRAH_ACCOUNTS
    Optional JSON mapping of designer usernames to passwords.

AFRAH_ENQUIRIES
    Set to 1 to receive public client enquiries.

Use a separate development database before production.

Never commit credentials.

## Privacy and limitations

Guest projects are stored in the current browser.

Signed-in team projects use the configured database.
Locally this defaults to SQLite.

The compact edition stores images inside project records.
Shared project records have a 3.6 MB size limit.
Optimise images or add external object storage for larger jobs.

Anyone with an active client review link can view the
shared proposal and submit feedback.

Configure rate limits, database backups and access controls
before using real client records in production.

Provider availability, image quality and quota are external
dependencies.

Material prices are editable examples. Confirm supplier stock,
actual rates and tax assumptions before issuing a quotation.

Floor plans are conceptual. Qualified professionals must
verify technical drawings and measurements.

Use the browser print dialog to save proposals as PDF.
