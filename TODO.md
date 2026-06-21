# PixelMate - TODO

## Step 1: Gather current implementation
- [x] Read existing frontend pages: landing (app/page.tsx), login, signup, create, dashboard, edit.
- [x] Read auth + avatars backend routes to understand JWT protection.

## Step 2: Add auth guard
- [x] Implement a guard that blocks /create, /dashboard, /edit/[id] for unauthenticated users.
- [x] Redirect unauthenticated users to /login.


## Step 3: Update login UI
- [x] Add “Google login” option only on /login (UI only, no OAuth wiring).
- [x] Keep existing email/password flow unchanged.


## Step 4: Landing page UX/UI upgrades
- [x] Improve landing visual style (spacing, hierarchy).

- [x] Add scroll-based reveal animations + subtle interactive effects.





## Step 5: Verification
- [x] Ensure private pages are inaccessible without a token.

- [ ] Ensure Google button is visible (no backend call).
- [ ] Ensure landing animations play smoothly.

