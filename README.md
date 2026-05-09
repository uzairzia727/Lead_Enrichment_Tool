# ENRICHING: Autonomous Lead Infrastructure & AI Outreach System

An advanced, end-to-end pipeline designed to automate client acquisition for IT services (AI/ML, Full Stack, Data, & App Dev). This system replaces expensive enrichment tools with custom scraping and AI-driven intent analysis to target startups and high-value organizations globally[cite: 1].

## 🚀 Overview
The **ENRICHING** system is built to minimize overhead while maximizing conversion[cite: 1]. It identifies "intent signals" from platforms like LinkedIn and local business directories, enriches the data using LLMs, and executes multi-channel outreach through Email, WhatsApp, and AI Voice Agents[cite: 1].

## 🛠 Core Features
* **Headless Lead Extraction**: Automated scraping using Playwright to bypass traditional data enrichment costs[cite: 1].
* **AI Intent Scoring**: Uses **Groq (Llama 3)** to analyze "About" sections and job posts to identify companies with immediate IT needs[cite: 1].
* **Dynamic Personalization**: Generates unique, technical openers that reference a prospect's specific tech stack or recent company news[cite: 1].
* **Multi-Channel Pipeline**:[cite: 1]
    * **Email**: Automated Gmail sequences[cite: 1].
    * **WhatsApp**: Direct business messaging[cite: 1].
    * **Vapi**: Autonomous AI Voice Agent for appointment setting[cite: 1].
* **CRM Integration**: Real-time data logging into Google Sheets for lead tracking and meeting scheduling[cite: 1].

## 🏗 System Architecture
1. **Source**: Scrape LinkedIn (Sales Nav) or Local Directories (Google Maps)[cite: 1].
2. **Filter**: AI classifies the lead (e.g., "Needs SEO," "Scaling AI Team," "Inventory Issue")[cite: 1].
3. **Engage**: Automated outreach via the most relevant channel[cite: 1].
4. **Convert**: Meeting scheduled via Cal.com/Calendly and logged in Sheets[cite: 1].

## 💻 Tech Stack
* **Backend**: Python 3.12+[cite: 1]
* **AI Brain**: Groq API, OpenAI API[cite: 1]
* **Automation**: n8n, Playwright[cite: 1]
* **Outreach**: Vapi (Voice), WhatsApp Business API, Gmail SMTP[cite: 1]
* **Database**: Google Sheets API[cite: 1]

## ⚙️ Setup & Installation

### 1. Clone the Repository
```bash
git clone [https://github.com/uzairzia727/ENRICHING.git](https://github.com/uzairzia727/ENRICHING.git)
cd ENRICHING
```[cite: 1]

### 2. Configure Virtual Environment
```powershell
python -m venv venv
& ".\venv\Scripts\Activate.ps1"
pip install -r requirements.txt
```[cite: 1]

### 3. Environment Variables
Create a `.env` file in the root directory based on the provided `.env.example`[cite: 1]:
```text
GROQ_API_KEY=your_key
SERP_API_KEY=your_key
VAPI_API_KEY=your_key
GMAIL_ADDRESS=your_email@gmail.com
GMAIL_APP_PASS=your_app_password
```[cite: 1]

## 🔒 Security Note
**Never commit your `.env` or `credentials.json` files**[cite: 1]. These are included in the `.gitignore` to prevent API key leaks[cite: 1]. Always use the `.env.example` template for deployment[cite: 1].

## 🎓 Project Context
Developed as part of a final portfolio in **AI Architecture and Computer Engineering (May 2026)**[cite: 1]. This system demonstrates the ability to build scalable, autonomous revenue engines using modern AI frameworks[cite: 1].
