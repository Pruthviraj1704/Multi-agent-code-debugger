# 🐛 Multi-Agent Debugger

**A LangGraph-powered multi-agent system that automatically debugs Python code using AI.**

Built with LangGraph, LangChain, and Groq for ultra-fast LLM inference.

![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)
![LangGraph](https://img.shields.io/badge/LangGraph-Powered-green.svg)
![Groq](https://img.shields.io/badge/Groq-Ultra%20Fast-orange.svg)

## 🎯 What It Does

Give it any buggy Python code, and watch the multi-agent system:

1. **🔍 Analyze** - The Code Analyzer Agent detects bugs, inefficiencies, and issues
2. **🔧 Fix** - The Fixer Agent applies patches based on the analysis
3. **▶️ Run** - The Runner Agent executes the fixed code in a sandbox
4. **🔄 Retry** - If execution fails, the Supervisor routes back for re-analysis

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     SUPERVISOR                               │
│         (Routes between agents based on state)               │
└─────────────────────────────────────────────────────────────┘
                              │
         ┌────────────────────┼────────────────────┐
         ▼                    ▼                    ▼
┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
│  🔍 ANALYZER    │  │  🔧 FIXER       │  │  ▶️ RUNNER      │
│                 │  │                 │  │                 │
│ • Detect bugs   │──│ • Apply fixes   │──│ • Execute code  │
│ • Find issues   │  │ • Patch code    │  │ • Catch errors  │
│ • Rate severity │  │ • Validate      │  │ • Report output │
└─────────────────┘  └─────────────────┘  └─────────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │  ✅ COMPLETE    │
                    │  or 🔄 RETRY    │
                    └─────────────────┘
```

## 🚀 Quick Start

### 1. Clone & Install

```bash
# Install dependencies
pip install -r requirements.txt
```

### 2. Set Up Groq API Key

Get your free API key from [console.groq.com](https://console.groq.com/)

Create a `.env` file:
```bash
GROQ_API_KEY=your_groq_api_key_here
```

### 3. Run the App

```bash
streamlit run app.py
```

Open http://localhost:8501 in your browser.

## 🧪 Demo Scripts Included

The app comes with sample buggy scripts to demonstrate the debugging:

| Script | Bugs |
|--------|------|
| 🔢 Calculator with Bugs | Missing colon in for loop |
| 📝 String Processor | Unclosed bracket |
| 🔄 Fibonacci Generator | Missing colon, unclosed parenthesis |
| 📊 Data Processor | Incorrect dict iteration |
| ✅ Clean Code | No bugs (baseline test) |

## 🛠️ Tech Stack

- **[LangGraph](https://github.com/langchain-ai/langgraph)** - Multi-agent orchestration and state management
- **[LangChain](https://langchain.com/)** - LLM application framework
- **[Groq](https://groq.com/)** - Ultra-fast LLM inference (Llama 3.3 70B)
- **[Streamlit](https://streamlit.io/)** - Beautiful interactive UI

## 📁 Project Structure

```
multi-agent-debugger/
├── agents/
│   ├── __init__.py      # Package exports
│   ├── state.py         # State definitions (Pydantic models)
│   ├── graph.py         # LangGraph workflow & agents
│   └── logger.py        # Logging configuration
├── logs/                # Log files (auto-created)
├── app.py               # Streamlit UI
├── run_cli.py           # Command-line interface
├── requirements.txt     # Dependencies
└── README.md           # You are here!
```

## 🎨 Features

- **Real-time workflow visualization** - Watch agents work step-by-step
- **Retry mechanism** - Automatic re-analysis if fixes don't work
- **Sandboxed execution** - Safe code running environment
- **Beautiful dark theme UI** - Hackathon-ready demo
- **Configurable iterations** - Control retry depth
- **Comprehensive logging** - Detailed logs for debugging and analysis

## 📊 Logging

The debugger includes comprehensive logging to help diagnose issues:

- **Console logs** - Real-time INFO level logs in the terminal
- **File logs** - Detailed DEBUG level logs saved to `logs/debugger_YYYYMMDD_HHMMSS.log`
- **Agent tracking** - Logs every step: LLM requests, responses, parsing, state transitions
- **Error details** - Full stack traces and error context

Logs include:
- 🔍 **Analyzer**: Code analysis, bug detection, JSON parsing
- 🔧 **Fixer**: Code fixes, changes made, before/after comparison
- ▶️ **Runner**: Code execution, output capture, error handling
- 🔄 **Supervisor**: Routing decisions, state transitions

Check the `logs/` directory after running to see detailed execution traces!

## 🏆 Hackathon Ready

This project demonstrates:
- ✅ Multi-agent AI systems
- ✅ LangGraph state management
- ✅ Supervisor pattern for agent routing
- ✅ Retry loops and error recovery
- ✅ Real-world practical application
- ✅ Modern, polished UI

## 📝 License

MIT License - Use freely for hackathons, learning, and projects!

---

Built with ❤️ for AI hackathons

