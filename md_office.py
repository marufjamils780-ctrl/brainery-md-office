FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    fonts-dejavu-core \
    curl \
    && mkdir -p /usr/share/fonts/truetype/noto \
    && curl -fsSL https://github.com/google/fonts/raw/main/ofl/notosansbengali/NotoSansBengali%5Bwdth%2Cwght%5D.ttf -o /usr/share/fonts/truetype/noto/NotoSansBengali-Bold.ttf \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir \
    streamlit \
    crewai \
    google-genai \
    python-docx \
    pypdf \
    pillow \
    requests \
    edge-tts \
    moviepy==1.0.3 \
    imageio-ffmpeg \
    fpdf \
    pandas \
    openpyxl \
    duckduckgo-search

WORKDIR /app
COPY . /app

EXPOSE 7860
CMD ["python", "-m", "streamlit", "run", "md_office.py", "--server.port=7860", "--server.address=0.0.0.0"]