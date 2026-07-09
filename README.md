# GeM Bid Insights Dashboard

## Project Overview

GeM Bid Insights is a comprehensive dashboard for tracking and analyzing Government e-Marketplace (GeM) bid opportunities.

## Development Setup

To set up the project locally, follow these steps:

### API Configuration

The frontend uses dynamic API URLs that automatically work in both development and production environments:

- **Development**: Uses Vite proxy (`/api` → `http://localhost:8001`)
- **Production**: Uses `VITE_BACKEND_URL` environment variable

To configure a custom backend URL in production:
1. Create a `.env` file based on `.env.example`
2. Set `VITE_BACKEND_URL` to your backend server URL

This configuration allows the same frontend code to work across different environments without code changes.

**Prerequisites**

- Node.js and npm installed
- Python 3.8+ with pip

**Installation**

```sh
# Step 1: Clone the repository
git clone <YOUR_GIT_URL>

# Step 2: Navigate to the project directory
cd gem-bid-insights

# Step 3: Install frontend dependencies
npm install

# Step 4: Install Python dependencies
pip install fastapi uvicorn playwright pandas pdfplumber openpyxl requests

# Step 5: Install Playwright browsers
playwright install chromium

# Step 6: Start the development servers
# Terminal 1: Start the Python API server
cd public/python
uvicorn gem_api:app --reload --port 8000

# Terminal 2: Start the React frontend
cd ../..
npm run dev
```

**Edit a file directly in GitHub**

- Navigate to the desired file(s).
- Click the "Edit" button (pencil icon) at the top right of the file view.
- Make your changes and commit the changes.

**Use GitHub Codespaces**

- Navigate to the main page of your repository.
- Click on the "Code" button (green button) near the top right.
- Select the "Codespaces" tab.
- Click on "New codespace" to launch a new Codespace environment.
- Edit files directly within the Codespace and commit and push your changes once you're done.

## Technologies Used

This project is built with:

- Vite
- TypeScript
- React
- shadcn-ui
- Tailwind CSS
- FastAPI
- Python
- Playwright
- Pandas
- Excel

## Deployment

To deploy this application:

1. Build the frontend: `npm run build`
2. Deploy the frontend build to a static hosting service
3. Deploy the Python API to a server that supports Python applications
4. Configure the frontend to point to your deployed API endpoint

## Features

- Real-time GeM bid scanning
- Keyword-based search
- PDF data extraction
- Excel export capabilities
- Interactive dashboard with filtering and sorting
