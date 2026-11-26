# Recovery notes

## Rebuilt frontend files
The following frontend application files were corrupted in the supplied recovery data, so functional replacements were created:
- `src/components/layout/Sidebar.tsx`
- `src/components/layout/Navbar.tsx`
- `src/components/chat/ChatInterface.tsx`
- `src/pages/landing/LandingPage.tsx`
- `src/pages/auth/Login.tsx`
- `src/pages/auth/Signup.tsx`
- `src/pages/app/Home.tsx`
- `src/pages/app/Documents.tsx`
- `src/pages/app/Upload.tsx`
- `src/pages/app/DocumentDetail.tsx`
- `src/pages/app/HumanReview.tsx`
- `src/pages/app/Reports.tsx`
- `src/pages/app/Settings.tsx`
- `src/routes/index.tsx`
- `src/components/AppShell.tsx`

## Git-recovered backend files
Most corrupted backend source files were replaced with clean dangling Git blobs from the recovered `.git` object database.

## Not included
Obvious corrupted/empty root artifacts such as `0.1.0`, `uninstall.txt`, `curl`, `netsh`, and `python` were excluded because they were not required application source and their recovered bytes were invalid.

## Next step
From `frontend`, use `npm install` and then `npm run build`. From the project root, run the backend using the recovered Python requirements/environment.
