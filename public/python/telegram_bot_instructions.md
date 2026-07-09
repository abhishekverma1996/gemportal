# MSSPL GeM Intelligence Telegram Bot

This is a standalone Telegram bot that reads data from the GeM scanner Excel file and provides bid information through Telegram commands.

## Setup Instructions

### 1. Install Dependencies
```bash
pip install "python-telegram-bot>=20.0,<21.0" pandas openpyxl python-dotenv
```

**Important:** Make sure you install `python-telegram-bot` version 20.x. Do NOT install a package simply called `telegram` as this is a different package and will cause import errors.

If you encounter issues, first uninstall any existing telegram packages:
```bash
pip uninstall telegram python-telegram-bot -y
pip install "python-telegram-bot>=20.0,<21.0" pandas openpyxl python-dotenv
```

### 2. Environment Variable
Set the Telegram bot token as an environment variable:

**Method 1: Using .env file (Recommended)**
1. Edit the `.env` file in the same directory as the bot
2. Replace `YOUR_TELEGRAM_BOT_TOKEN_HERE` with your actual bot token

**Method 2: Direct environment variable**
```bash
export GEM_BOT_TOKEN="your_telegram_bot_token_here"
```

On Windows:
```cmd
set GEM_BOT_TOKEN=your_telegram_bot_token_here
```

### 3. File Location
Make sure the bot can find the Excel file. By default, it looks for:
- `./data/GeM_Final_Master_Report_V11.xlsx` (in the data subdirectory of the script location)
- `../data/GeM_Final_Master_Report_V11.xlsx` (one level up in data folder)
- `../../data/GeM_Final_Master_Report_V11.xlsx` (two levels up in data folder)
- `GeM_Final_Master_Report_V11.xlsx` (in the current working directory)

The bot is configured to read from `GeM_Final_Master_Report_V11.xlsx` which should be located in the public/data folder.

## How to Run

Run the bot as a separate process (independent of the scanner):

```bash
python telegram_bot.py
```

## Commands Available

### `/start`
Shows:
- Welcome message
- Today's stats (New, Extended, Expired bids from MASTER_DATA_PDF)
- Tracked keywords from KEYWORDS sheet
- Instructions for other commands

### `/keyword <word>`
Returns latest 5 bids ending today or tomorrow that match the keyword in:
- GeM Search Keyword
- Item Category  
- BOQ Title

Filters out expired bids.

### `/keywordbidvalue <word>`
Returns top 5 highest bid value bids ending today or tomorrow that match the keyword.

## Data Sources

The bot reads only from:
- `MASTER_DATA_PDF` sheet (for bid information)
- `KEYWORDS` sheet (for tracked keywords)

It does NOT read from ALL_BIDS or RELEVANT_BIDS sheets.

## Important Notes

- The bot runs as a completely separate process from the scanner
- It only reads data, never triggers scans or writes to Excel
- Excel file is opened in read-only mode
- All bid status and extension count values are read directly from the backend Excel without any recalculation