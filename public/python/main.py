"""
Main entry point for the GeM Insights API
"""
import os
from dotenv import load_dotenv
import uvicorn
from api.app import app

# Load environment variables
load_dotenv()

# Change to the script's directory to ensure .env is found
os.chdir(os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)