# DocFlow — MS Word-like Editor with Streamlit Hosting

A fully self-contained document editor that runs in Streamlit.

## Features
- Rich-text editor (bold, italic, headings, tables, lists, links, images, colours)
- Find bar, zoom, undo/redo, right-click context menu
- **Share & Host** modal:
  - Unique QR code per document (downloadable as SVG)
  - Live Streamlit preview mock
  - Storage backends: GitHub, Google Drive, AWS S3/R2, Local
  - Open-source backup: Gitea, Nextcloud, MinIO, Forgejo
  - Auto-generated `app.py` code ready to deploy on Streamlit Cloud

## Run locally

```bash
pip install streamlit
streamlit run app.py
```

## Deploy to Streamlit Cloud

1. Push this repo to GitHub
2. Go to https://share.streamlit.io → New app
3. Select your repo + `app.py`
4. Click Deploy

## Project structure

```
docflow/
├── app.py               # Main Streamlit app
├── requirements.txt
├── .streamlit/
│   └── config.toml      # Theme + server settings
└── README.md
```
# Docflow
