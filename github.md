# GitHub Setup & Push Guide — AVN Nexora

Repository: `https://github.com/Anugula98/avn-nexora.git`

## Push Existing Local Repository

```powershell
git branch -M main
git remote add origin https://github.com/Anugula98/avn-nexora.git
git push -u origin main
```

## Troubleshooting: `workflow` Scope Required for `.github/workflows/ci.yml`

If GitHub rejects the push with:

```text
! [remote rejected] main -> main (refusing to allow an OAuth App to create or update workflow `.github/workflows/ci.yml` without `workflow` scope)
```

Grant the `workflow` scope using one of these options:

### Option 1: GitHub CLI (`gh`)
```powershell
gh auth refresh -h github.com -s workflow
git push -u origin main
```

### Option 2: Personal Access Token (PAT)
1. Go to GitHub → **Settings** → **Developer settings** → **Personal access tokens** → **Tokens (classic)**.
2. Generate a new token with **`repo`** and **`workflow`** scopes.
3. Run `git push -u origin main` and authenticate with the new token.

### Option 3: SSH Remote
```powershell
git remote set-url origin git@github.com:Anugula98/avn-nexora.git
git push -u origin main
```
