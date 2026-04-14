# 📚 Automated Book Generation System

An AI-powered system that generates complete books with human-in-the-loop feedback, source-backed research, and intelligent content optimization.

## 🎯 Quick Overview

This system automates the entire book generation process:
1. **Outline Stage** – Generate structured outlines using AI with human feedback
2. **Chapter Generation** – Write chapters sequentially with context awareness
3. **Book Review** – Intelligent feedback analysis and iterative improvements
4. **Final Compilation** – Export as professional .docx documents

## 🛠️ Tech Stack

| Component | Tool |
|-----------|------|
| **Automation Engine** | Python + LangGraph |
| **LLM** | Groq API (openai/gpt-oss-120b) |
| **Database** | SQLite |
| **Source Research** | SerpAPI |
| **Email Notifications** | SMTP (Gmail) |
| **Document Generation** | python-docx |
| **Workflow Orchestration** | LangGraph StateGraph |

## 📋 Features

✅ **3-LLM Agent Architecture**
- LLM1: Input extraction & outline instructions
- LLM2: Outline & chapter generation
- LLM3: Feedback analysis & decision making

✅ **Source-Backed Research**
- SerpAPI integration for verified sources
- Automatic source retrieval before content generation
- Fallback to internal knowledge if sources unavailable

✅ **Context Awareness**
- Previous chapter summaries used for next chapter
- Maintains narrative consistency
- Builds on established themes

✅ **Human-in-the-Loop**
- Outline review & approval gates
- Full book review with selective improvements
- Intelligent feedback interpretation (no "APPROVE" keyword needed)

✅ **Database Persistence**
- All stages saved to SQLite
- Outline versioning
- Chapter tracking with summaries
- Feedback & improvement logs

✅ **Email Notifications**
- Alerts when outline ready for review
- Notification when book chapters complete
- Confirmation when book is ready

## 🚀 Setup

### Prerequisites
- Python 3.9+
- Active API keys for:
  - **Groq** (`GROQ_API_KEY`) – [groq.com](https://console.groq.com)
  - **SerpAPI** (`SERPAPI_KEY`) – [serpapi.com](https://serpapi.com)
  - **Gmail App Password** – [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)

### Installation

1. **Clone repository and navigate to folder**
   ```bash
   cd "e:\Media Book Generation"
   ```

2. **Create virtual environment**
   ```bash
   python -m venv venv
   .\venv\Scripts\Activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` with your API keys:
   ```
   GROQ_API_KEY=your_key_here
   SERPAPI_KEY=your_key_here
   EMAIL_SENDER=your_email@gmail.com
   EMAIL_APP_PASSWORD=your_app_password
   EMAIL_RECEIVER=recipient@gmail.com
   ```

## 📖 How to Use

### Basic Usage

```bash
python main.py
```

Then choose:
- **Option 1**: File input (CSV, JSON, TXT)
- **Option 2**: Raw text input

### Input Format

Provide book details (one of these formats):

**Option A: Raw Text**
```
Title: The Future of AI
Key Topics: Machine Learning, Neural Networks, AI Ethics, Applications
```

**Option B: JSON**
```json
{
  "title": "The Future of AI",
  "notes": "Focus on practical applications and ethics"
}
```

**Option C: CSV/TXT**
```
Title: The Future of AI
Notes: Comprehensive guide covering theory and practice
```

### Workflow & Feedback

1. **Outline Review**
   - System generates outline with sources
   - Review in console output
   - Provide feedback: "APPROVE" or specific improvements
   - System regenerates with feedback

2. **Chapter Generation**
   - System generates each chapter using:
     - SerpAPI sources
     - Previous chapter context
     - Outline structure
   - All chapters display for review

3. **Book Review & Approval**
   - Review complete book content
   - Provide approval or feedback
   - System intelligently detects intention ("looks good", "needs improvement", etc.)
   - Iteratively improves chapters as needed

4. **Final Output**
   - Generates `.docx` file with formatting
   - Displays file location
   - Email confirmation sent

## ⚙️ Configuration

### Environment Variables (.env)

```env
# Required: Groq API Key
GROQ_API_KEY=gsk_xxxxxxxxxxxxx

# Required: SerpAPI Key for source research
SERPAPI_KEY=xxxxxxxxxxxxxxx

# Required: Email configuration (Gmail)
EMAIL_SENDER=your_email@gmail.com
EMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx
EMAIL_RECEIVER=recipient@gmail.com
```

### Database (SQLite)

Auto-initialized on first run. Stores:
- **workflows** – Book generation sessions
- **states** – State at each workflow step
- **outlines** – Outline versions
- **chapters** – Chapter content & summaries
- **feedback** – User feedback records
- **instructions** – LLM instructions (versioned)
- **book_feedback** – Full book review feedback
- **improvement_plans** – Improvement iterations

## 📁 Project Structure

```
e:\Media Book Generation\
├── main.py                 # Entry point
├── workflow.py            # LangGraph workflow (17 nodes)
├── database.py            # SQLite management
├── email_service.py       # Email notifications
├── search_service.py      # SerpAPI integration
├── .env                   # Configuration (keep secret!)
├── .env.example           # Template
├── requirements.txt       # Dependencies
├── outline_workflow.db    # SQLite database
└── Generated_Book_*.docx  # Output files
```

## 🔄 Workflow Stages

### 1. Input & Outline
- Extract title, notes, outline instructions → LLM1
- Search for sources → SerpAPI
- Generate outline → LLM2
- Human review & approval
- Optional: Regenerate with feedback

### 2. Chapter Generation
- Extract chapters from outline
- For each chapter:
  - Search for sources → SerpAPI
  - Use previous chapter summaries
  - Generate content → LLM2
  - Summarize for next chapter
  - Save to database

### 3. Book Review
- Display all chapters
- Collect human feedback
- Intelligent feedback analysis → LLM3
- If approved: proceed to compilation
- If changes needed: iterate improvements

### 4. Final Compilation
- Compile all chapters
- Format as .docx (title, TOC, chapters, page breaks)
- Save to working directory
- Send email notification

## 📊 Database Schema

### workflows
```
id, title, raw_input, created_at, status
```

### chapters
```
id, workflow_id, chapter_index, chapter_title, 
chapter_content, chapter_summary, version, created_at
```

### feedback
```
id, workflow_id, feedback_text, decision, created_at
```

### outlines
```
id, workflow_id, outline, version, created_at
```

[See database.py for full schema]

## 📄 Output Files

Generated books saved as:
```
Generated_Book_YYYYMMDD_HHMMSS.docx
```

Located in working directory. Contains:
- Professional title page
- Table of contents
- All chapters with formatting
- Page breaks between chapters
- 1.5x line spacing (APA format)

## 🔍 Source Integration

### How SerpAPI Works

1. **Before generating outline or chapter** → Search SerpAPI
2. **Retrieve top 5 verified sources** with titles, URLs, snippets
3. **Include sources in LLM prompt** for grounding content
4. **LLM generates using only source information** + previous context
5. **Fallback to internal knowledge** if no sources found

### Example Flow
```
User Input: "Write about Quantum Computing"
↓
Search: "Quantum Computing"
↓
SerpAPI Returns:
  - Nature: "Quantum advantage achieved"
  - MIT: "Introduction to quantum mechanics"
  - IBM: "Quantum computing systems"
↓
LLM Generates Chapter using these sources
↓
Output: Fact-checked, source-backed content
```

## ✉️ Email Notifications

System sends emails at 3 key moments:

1. **Outline Ready** – When outline generated, awaiting review
2. **Book Review Ready** – When all chapters ready for review
3. **Book Complete** – When final document generated with file path

Check spam folder if emails don't arrive.

## 🐛 Troubleshooting

### API Key Issues
**Error**: "APIStatusError" or "Invalid API key"
- **Solution**: Verify keys in `.env`
- Generate new keys if expired
- Restart system after updating `.env`

### SerpAPI Empty Results
**Error**: "[SEARCH] ⚠️ No results found"
- **Solution**: System falls back to internal knowledge
- Try more specific search terms in input
- Check internet connection

### Email Not Sending
**Error**: "SMTPAuthenticationError"
- **Solution**: 
  - Use App Password (not main Gmail password)
  - Enable 2FA on Gmail account
  - Check Gmail security settings
  - Verify sender/receiver emails are correct

### Memory Issues
**Error**: "MemoryError" or "Slow processing"
- **Solution**:
  - Check available system RAM
  - Reduce chapter count in requirements
  - Clear old database records

### Chapter Not Generating
**Error**: "ERROR: Index >= chapters"
- **Solution**:
  - Verify outline format (must have "Chapter X:" format)
  - Check database for errors
  - Restart workflow

## 📈 Performance Tips

1. **Use detailed input notes** – Better outlines = better chapters
2. **Provide specific feedback** – LLM improves faster with clarity
3. **Approve when satisfied** – Don't request unnecessary iterations
4. **Monitor SerpAPI usage** – Each search counts toward API limits

## 📞 Support

For issues:
1. Check `.env` configuration
2. Verify API keys are active
3. Review console output for error messages
4. Check database.py for schema issues

## 📝 License

Internal Project

## 🚀 Next Steps

- [ ] Add PDF export support
- [ ] Implement web UI
- [ ] Add Supabase integration
- [ ] Integrate Excel/Google Sheets input
- [ ] Add MS Teams webhooks
- [ ] Implement pause/resume workflows

---

**Generated**: April 2026 | **Version**: 1.0
