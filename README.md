# PixelMate

PixelMate is a web platform for creating personalized pixel-art desktop companions. Users can sign up, generate a companion from photo-guided traits and customization choices, save versions to their account, and download a Windows desktop runtime package.

## Project Structure

```text
frontend/          Next.js, TypeScript, TailwindCSS, Framer Motion
backend/           Flask, SQLAlchemy, SQLite, Gemini service boundary
desktop_runtime/   Python PyQt6 companion runtime template
docs/              Product and implementation notes
```

## Run The Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python run.py
```

The API runs at `http://localhost:5000/api`.

**Before deploying anywhere beyond your own machine**, edit `backend/.env`
and replace `SECRET_KEY` / `JWT_SECRET_KEY` with your own random values
(the `.env.example` defaults are placeholders only, never use them in
production). Never commit a real `.env` file — it's already excluded via
`.gitignore`.

## Run The Frontend

```powershell
cd frontend
npm install
npm run dev
```

The app runs at `http://localhost:3000`.

## Set Up "Sign in with Google" (optional)

The Login and Signup pages show a Google Sign-In button automatically once
it's configured — leave it unconfigured and it just stays hidden, the rest
of the app works normally either way.

1. Go to the [Google Cloud Console credentials page](https://console.cloud.google.com/apis/credentials)
   and create a new project (or pick an existing one).
2. Click **Create Credentials → OAuth client ID**. The first time, you'll
   be asked to configure an **OAuth consent screen** — choose "External",
   fill in an app name and your email, and save.
3. For the client ID itself, choose **Application type: Web application**.
4. Under **Authorized JavaScript origins**, add:
   - `http://localhost:3000` (for local development)
   - your production domain, once you have one (e.g. `https://yourapp.com`)
5. Click **Create**. Copy the **Client ID** it gives you (looks like
   `123456789-abc...apps.googleusercontent.com`).
6. Add it to **both**:
   - `backend/.env` → `GOOGLE_CLIENT_ID=<paste it here>`
   - `frontend/.env.local` → `NEXT_PUBLIC_GOOGLE_CLIENT_ID=<paste it here>`
     (same value in both — the backend uses it to verify tokens really were
     issued for this app, the frontend uses it to render the button)
7. Restart both the backend and frontend dev servers.

The backend verifies every Google sign-in token's signature against
Google's public keys before trusting it (see `backend/app/routes/auth.py`)
— it never just trusts whatever the browser sends. If someone signs in
with Google using an email that already has a password-based account, the
two are linked automatically rather than creating a duplicate account.

## Run The Desktop Companion

```powershell
cd desktop_runtime
setup.bat
```

This creates an isolated virtual environment, installs dependencies, starts
the companion, and registers it to auto-start (silently, no console window)
every time you log into Windows via a shortcut in your Startup folder — no
registry edits involved. The companion is controlled from the system tray
(notification area, bottom-right near the clock): right-click its icon for
Hide/Show and Quit. Run `uninstall_startup.bat` to remove the auto-start
entry at any time.

## MVP Scope

Implemented scaffold:

- Authentication API and screens
- Companion creation, saving, editing, deletion, regeneration
- Versioned avatar records
- Downloadable ZIP package generation
- Windows desktop runtime with idle, walk, sleep, dance, and click-reaction
  states, a right-click radial menu, drag-to-reposition, and a system tray
  icon for show/hide/quit
- Landing page, live demo preview, dashboard, create/edit flows

Gemini is isolated to structured avatar trait extraction in `backend/app/services/avatar_generator.py`; it never generates runtime code. AI trait extraction fails gracefully (falls back to manually-chosen traits) if the Gemini API is unreachable or misconfigured, so it never blocks avatar creation.

## Security Notes

- `backend/.env`, `backend/instance/*.db`, and any uploaded/generated user
  files are excluded via `.gitignore` and must never be committed.
- `backend/.env.example` and `frontend/.env.example` contain placeholder
  values only — copy them to `.env` / `.env.local` locally and fill in real
  values there.
- The desktop runtime's `setup.bat` generates `launch_silent.vbs` at
  install time, containing the absolute path to your local install — this
  file is gitignored and regenerates fresh on every machine.
