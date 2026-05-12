<div align="center">
<img width="1200" height="475" alt="GHBanner" src="https://github.com/user-attachments/assets/0aa67016-6eaf-458a-adb2-6e31a0763ed6" />
</div>

# Run and deploy your AI Studio app

This contains everything you need to run your app locally.

View your app in AI Studio: https://ai.studio/apps/59ad23f2-2c2d-4257-87ac-a7e16a86a9a0

## Run Locally

**Prerequisites:**  Node.js


1. Install dependencies:
   `npm install`
2. Set the `VITE_API_BASE_URL` in [.env.local](.env.local) to your backend URL (for local dev: `http://localhost:8000`)
3. Set `VITE_GOOGLE_CLIENT_ID` in [.env.local](.env.local) to your Google OAuth web client ID
4. Run the app:
   `npm run dev`
