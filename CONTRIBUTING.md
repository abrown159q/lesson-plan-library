# Contributing to Lesson Library

## Local setup
1. Clone the repo and create your own `.env` (never commit it):
   ```powershell
   copy .env.example .env
   ```
   Fill in `YCLAS_BASE_URL`, `YCLAS_API_KEY` (ask the owner privately), and `APP_BASE_URL` (public URL for uploaded files).
2. Run the server (Python 3.8+, stdlib only):
   ```powershell
   python server.py
   ```
   Open `http://localhost:8000`.

## Privacy rules
- **Never** commit `.env`, API keys, user tokens, `uploads/`, or `data/` files with real user data.
- `.env` and `uploads/` are gitignored. Check before committing:
  ```powershell
  git status
  git check-ignore .env
  git ls-files .env        # should print nothing
  ```
- Keep the GitHub repo private; share the API key only through a private channel.

## Making changes (collaborators)
1. Pull the latest `main`:
   ```powershell
   git checkout main
   git pull origin main
   ```
2. Create a branch for your change:
   ```powershell
   git checkout -b feature/short-description
   ```
3. Make the change and check it:
   ```powershell
   python -m py_compile server.py yclas_client.py store.py config.py generate_sample_pdfs.py
   # if you edited public/app.js and Node is available:
   node --check public/app.js
   ```
   Test in the browser: sign in, upload a plan with a file, download it, filter by tags, delete your own plan.
4. Commit and push your branch:
   ```powershell
   git add -A
   git commit -m "Short description of the change"
   git push -u origin feature/short-description
   ```
5. Open a **Pull Request** on GitHub against `main`, describe what changed, and request a review. Small, focused PRs are merged fastest.

## After a PR is merged
On the machine running the site:
```powershell
git checkout main
git pull origin main
```
Restart `python server.py` (`Ctrl+C`, then `python server.py`) so the updated code is loaded. If a Windows Scheduled Task runs the server, restart the task instead.

## Suggestions and bugs
Use **GitHub Issues** for ideas, bugs, and discussion before writing code. Include steps to reproduce and screenshots where helpful.
