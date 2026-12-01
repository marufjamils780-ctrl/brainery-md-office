import os
import re
import glob
import json
import base64
import asyncio
import urllib.parse
import requests
import pandas as pd
from datetime import datetime
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image, ImageDraw, ImageFont
import edge_tts
from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips, CompositeVideoClip
from docx import Document
from pypdf import PdfReader
from fpdf import FPDF
from duckduckgo_search import DDGS
from google import genai

st.set_page_config(page_title="Brainery 15-Member Executive Studio", page_icon="👑", layout="wide")

CUSTOM_CSS = '''
<style>
    .block-container { padding-top: 1.2rem; padding-bottom: 5rem; max-width: 1080px; }
    .stChatMessage { border-radius: 16px; padding: 14px 18px; margin-bottom: 12px; box-shadow: 0 2px 10px rgba(0,0,0,0.08); }
    .hero-banner {
        background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
        padding: 18px 24px;
        border-radius: 16px;
        color: white;
        margin-bottom: 16px;
        border: 1px solid #334155;
    }
    div[data-testid="stPopover"] > button {
        border-radius: 50% !important;
        width: 44px !important;
        height: 44px !important;
        font-size: 22px !important;
        font-weight: bold !important;
        padding: 0 !important;
        background-color: #1e293b !important;
        color: #38bdf8 !important;
        border: 1px solid #334155 !important;
    }
</style>
'''
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

BASE_DATA_DIR = "/tmp/brainery_office" if os.path.exists("/tmp") and os.name != "nt" else "projects"
VOICE_CLONE_DIR = f"{BASE_DATA_DIR}/voice_clone_vault"
os.makedirs(BASE_DATA_DIR, exist_ok=True)
os.makedirs(VOICE_CLONE_DIR, exist_ok=True)

PROJECTS = {
    "Brainery E-Learning BD": "1_Brainery_ELearning_BD",
    "Brainery Digital Madrasah": "2_Brainery_Digital_Madrasah",
    "Brainery Publications": "3_Brainery_Publications",
    "Institute of Research Network & Consultancy": "4_Research_Network_Consultancy"
}

for folder in PROJECTS.values():
    os.makedirs(f"{BASE_DATA_DIR}/{folder}/assets", exist_ok=True)
    os.makedirs(f"{BASE_DATA_DIR}/{folder}/outputs", exist_ok=True)
    os.makedirs(f"{BASE_DATA_DIR}/{folder}/temp_media", exist_ok=True)

TEAM_MEMBERS = [
    ("1. Arif Rahman", "Chief Executive Officer (CEO)", "Overall Strategy & Execution"),
    ("2. Dr. Hasan Mahmud", "Head of Research & AAOIFI Curriculum", "Shari'ah Standards & Academic Research"),
    ("3. Mufti Tariqul Islam", "Chief Shari'ah Compliance Advisor", "Shari'ah Audit & Fatwa Verification"),
    ("4. Nadia Islam", "Head of Digital Marketing", "Social Media Campaigns & Growth"),
    ("5. Shakil Ahmed", "Creative & Video Editor Director", "Banners, Visuals & Video Production"),
    ("6. Farhana Yasmin", "Digital Madrasah Coordinator", "Online Islamic & Arabic Courses"),
    ("7. Tanvir Hasan", "Chief Publication Editor", "Book Publishing & Editorial"),
    ("8. Sadia Afrin", "Operations & Event Manager", "Workshops, Webinars & Logistics"),
    ("9. Rafiqul Islam", "Finance & Pricing Strategist", "Budgeting, Fees & Revenue"),
    ("10. Mahbub Alam", "Corporate & B2B Lead", "Institutional Partnerships"),
    ("11. Nusrat Jahan", "Admission & Student Success Lead", "Enrollment & Community Support"),
    ("12. Zahidul Islam", "Tech & AI Automation Architect", "Systems, Forms & Tech Stack"),
    ("13. Rubaiya Sultana", "Bilingual Content & Script Writer", "Bengali, English & Arabic Copy"),
    ("14. Kamrul Hasan", "Market & Competitor Analyst", "Data Analysis & Market Research"),
    ("15. Mahmudul Haque", "Chief Quality & Audit Officer", "Final Proofreading & Quality Control")
]

BENGALI_FONT_PATH = "/tmp/NotoSansBengali-Bold.ttf"
if not os.path.exists(BENGALI_FONT_PATH):
    try:
        r = requests.get("https://github.com/google/fonts/raw/main/ofl/notosansbengali/NotoSansBengali%5Bwdth%2Cwght%5D.ttf", timeout=15)
        if r.status_code == 200:
            with open(BENGALI_FONT_PATH, "wb") as f:
                f.write(r.content)
    except Exception:
        pass

if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "engine": "System Ready",
            "content": "আসসালামু আলাইকুম **মারুফ ভাইয়া (MD)**! 👑 আপনার **১৫ জনের এক্সিকিউটিভ বোর্ডরুম**, **মাল্টি-API অটো-ফেইলওভার ইঞ্জিন (Gemini ➔ Groq ➔ OpenRouter ➔ Free Cloud)** এবং **🎬 ভিডিও এডিটর স্টুডিও** সম্পূর্ণ প্রস্তুত!\n\nআপনি নিচে সরাসরি ভয়েসে বা লিখে অর্ডার দিন অথবা ওপরের **🎬 Video Editor Studio** ট্যাবে গিয়ে নিজের মতো করে ভিডিও এডিট করুন।"
        }
    ]

# সাইডবার: মাল্টি-API অটো-রোটেশন ও টিম রোস্টার
with st.sidebar:
    st.title("👑 Brainery MD Studio")
    st.caption("MD: Md Maruf Hasan, CSAA")

    selected_name = st.selectbox("🏢 ওয়ার্কস্পেস নির্বাচন করুন:", list(PROJECTS.keys()))
    folder_name = PROJECTS[selected_name]
    assets_dir = f"{BASE_DATA_DIR}/{folder_name}/assets"
    outputs_dir = f"{BASE_DATA_DIR}/{folder_name}/outputs"
    temp_dir = f"{BASE_DATA_DIR}/{folder_name}/temp_media"

    st.divider()
    with st.expander("🔄 Multi-API Auto-Failover (লিমিট অটো-সুইচ)", expanded=True):
        st.caption("১টির লিমিট শেষ হলে অটোমেটিক পরের ক্লাউডে চলে যাবে:")
        gemini_key = st.text_input("1️⃣ Gemini API Key:", value=os.environ.get("GEMINI_API_KEY", ""), type="password")
        groq_key = st.text_input("2️⃣ Groq API Key (১৪,৪০০/দিন):", value=os.environ.get("GROQ_API_KEY", ""), type="password")
        openrouter_key = st.text_input("3️⃣ OpenRouter API Key:", value=os.environ.get("OPENROUTER_API_KEY", ""), type="password")
        st.info("4️⃣ Zero-Key Free Cloud (সবসময় অন থাকে)")

    with st.expander("👥 আপনার ১৫ জনের টিম দেখুন", expanded=False):
        for name, role, dept in TEAM_MEMBERS:
            st.markdown(f"**{name}** — *{role}*\n<small>{dept}</small>", unsafe_allow_html=True)

    st.divider()
    enable_web_research = st.toggle("🌐 লাইভ ওয়েব রিসার্চ", value=True)
    ask_before_acting = st.toggle("❓ তথ্য অসম্পূর্ণ থাকলে আগে প্রশ্ন করবে", value=True)

    st.divider()
    st.subheader("🎙️ ভয়েস ও ক্লোনিং")
    voice_lang = st.selectbox("ডিফল্ট ভিডিও কণ্ঠ:", ["Bengali Male (Pradeep)", "English Male (Andrew)", "Arabic Male (Hamed)"])
    voice_code = "bn-BD-PradeepNeural" if "Bengali" in voice_lang else ("ar-SA-HamedNeural" if "Arabic" in voice_lang else "en-US-AndrewNeural")
    fish_api_key = st.text_input("Fish Audio Key (ভয়েস ক্লোন):", value=os.environ.get("FISH_API_KEY", ""), type="password")
    use_my_voice = st.checkbox("নিজের ক্লোন করা কণ্ঠ ব্যবহার করো", value=True)

    if st.button("🧹 নতুন মিটিং / চ্যাট শুরু করুন", use_container_width=True):
        st.session_state.messages = [st.session_state.messages[0]]
        st.rerun()

# মাল্টি-API অটো-সুইচ ইঞ্জিন (Gemini -> Groq -> OpenRouter -> Pollinations Free Cloud)
def call_multi_api_waterfall(messages_history: list, g_key: str, grq_key: str, or_key: str):
    # ১. প্রথমে Google Gemini চেষ্টা করবে
    if g_key.strip():
        try:
            client = genai.Client(api_key=g_key.strip())
            full_prompt = "\n".join([f"{m['role'].upper()}: {m['content']}" for m in messages_history])
            for m_name in ["gemini-3.8-flash", "gemini-3.8-flash-lite"]:
                try:
                    resp = client.models.generate_content(model=m_name, contents=full_prompt)
                    if resp and resp.text and len(resp.text.strip()) > 15:
                        return resp.text.strip(), f"⚡ Gemini ({m_name})"
                except Exception:
                    continue
        except Exception:
            pass

    # ২. Gemini লিমিট শেষ হলে অটোমেটিক Groq-এ চলে যাবে
    if grq_key.strip():
        for g_mod in ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]:
            try:
                r = requests.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {grq_key.strip()}", "Content-Type": "application/json"},
                    json={"model": g_mod, "messages": messages_history, "temperature": 0.6},
                    timeout=50
                )
                if r.status_code == 200:
                    txt = r.json()["choices"][0]["message"]["content"].strip()
                    if len(txt) > 15:
                        return txt, f"🚀 Groq Cloud ({g_mod})"
            except Exception:
                continue

    # ৩. Groq লিমিট শেষ হলে অটোমেটিক OpenRouter-এ চলে যাবে
    if or_key.strip():
        for or_mod in ["meta-llama/llama-3.3-70b-instruct:free", "qwen/qwen-2.5-72b-instruct:free", "google/gemini-2.0-flash-exp:free"]:
            try:
                r = requests.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization": f"Bearer {or_key.strip()}", "Content-Type": "application/json"},
                    json={"model": or_mod, "messages": messages_history},
                    timeout=60
                )
                if r.status_code == 200:
                    txt = r.json()["choices"][0]["message"]["content"].strip()
                    if len(txt) > 15:
                        return txt, f"🔄 OpenRouter ({or_mod.split('/')[-1]})"
            except Exception:
                continue

    # ৪. সব শেষ হলে বা কোনো কী না থাকলে Zero-Key Free Cloud
    for alias in ["openai", "mistral", "llama"]:
        try:
            r = requests.post(
                "https://text.pollinations.ai/",
                headers={"Content-Type": "application/json"},
                json={"messages": messages_history, "model": alias, "seed": datetime.now().microsecond},
                timeout=75
            )
            if r.status_code == 200 and len(r.text.strip()) > 15:
                return r.text.strip(), f"☁️ Free Cloud Backup ({alias})"
        except Exception:
            continue

    return "", "⚠️ Offline"

def live_web_search(query: str) -> str:
    try:
        results = DDGS().text(query, max_results=4)
        return "\n".join([f"- {r.get('title')}: {r.get('body')}" for r in results]) if results else ""
    except Exception:
        return ""

def read_vault_context(a_dir: str) -> str:
    files = glob.glob(f"{a_dir}/*")
    if not files:
        return ""
    out = []
    for fp in files:
        fn = os.path.basename(fp)
        try:
            if fn.lower().endswith(".pdf"):
                r = PdfReader(fp)
                out.append(f"[File: {fn}]\n" + "\n".join([p.extract_text() or "" for p in r.pages[:8]])[:6000])
            elif fn.lower().endswith(".docx"):
                d = Document(fp)
                out.append(f"[File: {fn}]\n" + "\n".join([p.text for p in d.paragraphs])[:6000])
            elif fn.lower().endswith(".txt"):
                with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                    out.append(f"[File: {fn}]\n" + f.read()[:6000])
        except Exception:
            pass
    return "\n\n".join(out)

def get_smart_font(text: str, size: int = 38):
    if re.search(r"[\u0980-\u09FF]", text) and os.path.exists(BENGALI_FONT_PATH):
        return ImageFont.truetype(BENGALI_FONT_PATH, size)
    fp = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    return ImageFont.truetype(fp, size) if os.path.exists(fp) else ImageFont.load_default()

def generate_pro_banner(prompt: str, save_path: str, headline: str = "", subtext: str = "", banner_type: str = "facebook_square", logo_dir: str = ""):
    size_map = {"facebook_square": (1080, 1080), "linkedin_wide": (1200, 627), "youtube_hd": (1280, 720), "reels_vertical": (720, 1280)}
    w, h = size_map.get(banner_type, (1280, 720))
    clean_prompt = urllib.parse.quote(f"{prompt}, corporate luxury aesthetic, deep navy and gold accents, clean composition, no text")
    url = f"https://image.pollinations.ai/prompt/{clean_prompt}?width={w}&height={h}&nologo=true&seed={datetime.now().microsecond}"
    try:
        resp = requests.get(url, timeout=30)
        if resp.status_code == 200:
            with open(save_path, "wb") as f:
                f.write(resp.content)
        else:
            Image.new("RGB", (w, h), color=(15, 35, 65)).save(save_path)
    except Exception:
        Image.new("RGB", (w, h), color=(15, 35, 65)).save(save_path)

    base = Image.open(save_path).convert("RGBA").resize((w, h))
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    box_top = int(h * 0.72)
    draw.rectangle([(0, box_top), (w, h)], fill=(10, 22, 42, 225))
    draw.rectangle([(0, box_top), (w, box_top + 6)], fill=(212, 175, 55, 255))

    if headline:
        draw.text((40, box_top + 22), headline[:65], fill=(255, 255, 255, 255), font=get_smart_font(headline, int(w * 0.036)))
    if subtext:
        draw.text((40, box_top + int(h * 0.10)), subtext[:85], fill=(230, 210, 150, 255), font=get_smart_font(subtext, int(w * 0.024)))

    logos = glob.glob(f"{logo_dir}/*logo*.png") + glob.glob(f"{logo_dir}/*logo*.jpg")
    if logos:
        try:
            lg = Image.open(logos[0]).convert("RGBA")
            lg.thumbnail((int(w * 0.14), int(w * 0.14)))
            base.paste(lg, (w - lg.width - 35, 30), lg)
        except Exception:
            pass
    Image.alpha_composite(base, overlay).convert("RGB").save(save_path)
    return save_path

def apply_overlay_to_uploaded_img(uploaded_img_path: str, save_path: str, headline: str, subtext: str, aspect: str = "youtube_hd"):
    size_map = {"youtube_hd": (1280, 720), "reels_vertical": (720, 1280)}
    w, h = size_map.get(aspect, (1280, 720))
    base = Image.open(uploaded_img_path).convert("RGBA").resize((w, h))
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    if headline or subtext:
        box_top = int(h * 0.74)
        draw.rectangle([(0, box_top), (w, h)], fill=(10, 22, 42, 220))
        draw.rectangle([(0, box_top), (w, box_top + 5)], fill=(212, 175, 55, 255))
        if headline:
            draw.text((40, box_top + 20), headline[:60], fill=(255, 255, 255, 255), font=get_smart_font(headline, int(w * 0.035)))
        if subtext:
            draw.text((40, box_top + int(h * 0.09)), subtext[:80], fill=(230, 210, 150, 255), font=get_smart_font(subtext, int(w * 0.023)))
    Image.alpha_composite(base, overlay).convert("RGB").save(save_path)
    return save_path

async def _tts_async(text: str, voice: str, out_mp3: str):
    await edge_tts.Communicate(text, voice).save(out_mp3)

def synthesize_voice(text: str, out_audio_path: str, backup_voice: str, use_clone: bool, f_key: str):
    saved_voice_path = os.path.join(VOICE_CLONE_DIR, "md_master_voice.wav")
    saved_ref_txt_path = os.path.join(VOICE_CLONE_DIR, "md_master_voice.txt")
    if use_clone and f_key and os.path.exists(saved_voice_path):
        try:
            with open(saved_voice_path, "rb") as af:
                ref_b64 = base64.b64encode(af.read()).decode("utf-8")
            ref_txt = "আসসালামু আলাইকুম।"
            if os.path.exists(saved_ref_txt_path):
                with open(saved_ref_txt_path, "r", encoding="utf-8") as tf:
                    ref_txt = tf.read().strip()
            r = requests.post(
                "https://api.fish.audio/v1/tts",
                json={"text": text, "format": "mp3", "references": [{"audio": ref_b64, "text": ref_txt}]},
                headers={"Authorization": f"Bearer {f_key.strip()}", "Content-Type": "application/json"},
                timeout=45
            )
            if r.status_code == 200 and len(r.content) > 1000:
                with open(out_audio_path, "wb") as out_f:
                    out_f.write(r.content)
                return True
        except Exception:
            pass
    asyncio.run(_tts_async(text, backup_voice, out_audio_path))
    return False

def build_motion_video(scenes: list, voice: str, out_mp4: str, temp_folder: str, logo_folder: str, use_clone: bool, f_key: str, aspect: str = "youtube_hd"):
    size_map = {"youtube_hd": (1280, 720), "reels_vertical": (720, 1280)}
    vw, vh = size_map.get(aspect, (1280, 720))
    clips = []
    for idx, sc in enumerate(scenes):
        img_path = os.path.join(temp_folder, f"scene_{idx}_{datetime.now().microsecond}.png")
        aud_path = os.path.join(temp_folder, f"scene_{idx}_{datetime.now().microsecond}.mp3")
        if sc.get("custom_image") and os.path.exists(sc["custom_image"]):
            apply_overlay_to_uploaded_img(sc["custom_image"], img_path, sc.get("screen_text", ""), sc.get("sub_text", ""), aspect)
        else:
            generate_pro_banner(sc.get("image_prompt", "Islamic finance studio"), img_path, sc.get("screen_text", ""), sc.get("sub_text", ""), aspect, logo_folder)

        synthesize_voice(sc.get("narration", "স্বাগতম।"), aud_path, voice, use_clone, f_key)
        audio_clip = AudioFileClip(aud_path)
        dur = max(audio_clip.duration + 0.5, 4.0)
        img_clip = ImageClip(img_path).set_duration(dur).resize(lambda t: 1 + 0.04 * (t / dur)).set_position(("center", "center"))
        framed = CompositeVideoClip([img_clip], size=(vw, vh)).set_audio(audio_clip)
        if idx > 0:
            framed = framed.crossfadein(0.6)
        clips.append(framed)
    final_video = concatenate_videoclips(clips, method="compose", padding=-0.6)
    final_video.write_videofile(out_mp4, fps=24, codec="libx264", audio_codec="aac", verbose=False, logger=None)
    final_video.close()
    return out_mp4

def save_all_deliverables(content_text: str, base_path: str, title: str):
    docx_p, pdf_p, xlsx_p = f"{base_path}.docx", f"{base_path}.pdf", f"{base_path}.xlsx"
    doc = Document()
    doc.add_heading(title, level=1)
    for line in content_text.split("\n"):
        doc.add_paragraph(line)
    doc.save(docx_p)

    pdf = FPDF()
    pdf.add_page()
    if os.path.exists(BENGALI_FONT_PATH):
        try:
            pdf.add_font("NotoBengali", "", BENGALI_FONT_PATH)
            pdf.set_font("NotoBengali", size=12)
        except Exception:
            pdf.set_font("Helvetica", size=11)
    else:
        pdf.set_font("Helvetica", size=11)

    clean_text = re.sub(r"[#*`]", "", content_text)
    for line in clean_text.split("\n"):
        if line.strip():
            try:
                pdf.multi_cell(0, 8, text=line.strip())
            except Exception:
                pdf.multi_cell(0, 8, text=line.encode("latin-1", "replace").decode("latin-1"))
    pdf.output(pdf_p)

    rows = [{"Serial": i + 1, "Deliverable": l.strip()} for i, l in enumerate(clean_text.split("\n")) if l.strip()]
    pd.DataFrame(rows).to_excel(xlsx_p, index=False)
    return docx_p, pdf_p, xlsx_p

# টপ হিরো হেডার
st.markdown(f"""
<div class="hero-banner">
    <h3 style="margin:0; color:#fbbf24;">👑 {selected_name} — Executive Command & Media Studio</h3>
    <p style="margin:4px 0 0 0; font-size:14px; color:#cbd5e1;">১৫ জনের বোর্ডরুম টিম • Gemini ➔ Groq ➔ OpenRouter অটো-সুইচ • বিল্ট-ইন ভিডিও এডিটর</p>
</div>
""", unsafe_allow_html=True)

# প্রধান ২টি ট্যাব: (১) বোর্ডরুম মিটিং রুম ও (২) ভিডিও এডিটর স্টুডিও
tab_boardroom, tab_video_editor = st.tabs(["🏛️ ১৫ জনের বোর্ডরুম মিটিং রুম (Live Chat & Voice)", "🎬 Video Editor Studio (মোশন ভিডিও এডিটর)"])

# ==========================================
# ট্যাব ১: বোর্ডরুম মিটিং রুম
# ==========================================
with tab_boardroom:
    b1, b2, b3 = st.columns([2, 1, 1])
    quick_prompt = None
    with b1:
        if st.button("🎙️ ১৫ জনের বোর্ডরুম মিটিং ডাকুন", type="primary", use_container_width=True):
            quick_prompt = f"বোর্ডরুম মিটিং শুরু করো: {selected_name}-এর আগামী ১ মাসের গ্রোথ, মার্কেটিং, কোর্স ও পাবলিকেশন পরিকল্পনা নিয়ে ১৫ জন ডিপার্টমেন্ট হেডের মতামত ও অ্যাকশন প্ল্যান উপস্থাপন করো।"
    with b2:
        if st.button("📕 সর্বশেষ রিপোর্টের PDF ও Word দিন", use_container_width=True):
            quick_prompt = "আগের পুরো আলোচনা ও রিপোর্টটি একটি গোছানো এক্সিকিউটিভ ডকুমেন্ট (PDF, Word ও Excel) আকারে তৈরি করে দাও।"
    with b3:
        if st.button("📣 নতুন ক্যাম্পেইন শুরু করুন", use_container_width=True):
            quick_prompt = f"{selected_name}-এর জন্য একটি নতুন প্রমোশনাল ক্যাম্পেইন পরিকল্পনা করো (তথ্য বাকি থাকলে আগে আমাকে প্রশ্ন করো)।"

    for idx, msg in enumerate(st.session_state.messages):
        with st.chat_message(msg["role"], avatar="👑" if msg["role"] == "assistant" else "🧑‍💼"):
            if msg.get("engine"):
                st.caption(f"⚙️ Active Brain: {msg['engine']}")
            if msg.get("thinking"):
                with st.expander("💭 Boardroom Thinking & Research Log (১৫ জনের টিমের বিশ্লেষণ)", expanded=False):
                    st.markdown(msg["thinking"])
            st.markdown(msg["content"])

            if msg.get("fb_draft") or msg.get("li_draft"):
                c1, c2 = st.columns(2)
                if msg.get("fb_draft"):
                    with c1:
                        st.markdown("#### 📘 Facebook Draft")
                        st.code(msg["fb_draft"], language="markdown")
                        st.link_button("🌐 Facebook খুলুন", "https://www.facebook.com/", use_container_width=True)
                if msg.get("li_draft"):
                    with c2:
                        st.markdown("#### 💼 LinkedIn Draft")
                        st.code(msg["li_draft"], language="markdown")
                        st.link_button("🌐 LinkedIn খুলুন", "https://www.linkedin.com/feed/", use_container_width=True)

            if msg.get("images"):
                icols = st.columns(min(len(msg["images"]), 2))
                for i_img, ip in enumerate(msg["images"]):
                    if os.path.exists(ip):
                        icols[i_img % 2].image(ip, use_container_width=True)
                        with open(ip, "rb") as f:
                            icols[i_img % 2].download_button("⬇️ ব্যানার ডাউনলোড", f, file_name=os.path.basename(ip), key=f"img_{idx}_{i_img}")

            if msg.get("video") and os.path.exists(msg["video"]):
                st.video(msg["video"])
                with open(msg["video"], "rb") as f:
                    st.download_button("🎬 ভিডিও ডাউনলোড (.mp4)", f, file_name=os.path.basename(msg["video"]), key=f"vid_{idx}")

            if msg.get("docs"):
                dcols = st.columns(3)
                if msg["docs"].get("pdf") and os.path.exists(msg["docs"]["pdf"]):
                    with open(msg["docs"]["pdf"], "rb") as f:
                        dcols[0].download_button("📕 PDF ডাউনলোড (.pdf)", f, file_name=os.path.basename(msg["docs"]["pdf"]), key=f"p_{idx}")
                if msg["docs"].get("docx") and os.path.exists(msg["docs"]["docx"]):
                    with open(msg["docs"]["docx"], "rb") as f:
                        dcols[1].download_button("📄 Word ডাউনলোড (.docx)", f, file_name=os.path.basename(msg["docs"]["docx"]), key=f"d_{idx}")
                if msg["docs"].get("xlsx") and os.path.exists(msg["docs"]["xlsx"]):
                    with open(msg["docs"]["xlsx"], "rb") as f:
                        dcols[2].download_button("📊 Excel ডাউনলোড (.xlsx)", f, file_name=os.path.basename(msg["docs"]["xlsx"]), key=f"x_{idx}")

    # লাইভ ভয়েস টাইপিং বার
    LIVE_VOICE_WIDGET = '''
    <div style="background:#0f172a; padding:12px; border-radius:10px; color:white; font-family:sans-serif;">
      <div style="display:flex; gap:6px; margin-bottom:8px; flex-wrap:wrap;">
        <button onclick="setLang('bn-BD', this)" class="lbtn" style="padding:5px 12px; border-radius:6px; border:1px solid #10b981; background:#10b981; color:#000; font-weight:bold; cursor:pointer;">🇧🇩 বাংলা</button>
        <button onclick="setLang('en-US', this)" class="lbtn" style="padding:5px 12px; border-radius:6px; border:1px solid #475569; background:#1e293b; color:#fff; cursor:pointer;">🇺🇸 English</button>
        <button onclick="setLang('ar-SA', this)" class="lbtn" style="padding:5px 12px; border-radius:6px; border:1px solid #475569; background:#1e293b; color:#fff; cursor:pointer;">🇸🇦 العربية</button>
        <button onclick="setLang('ur-PK', this)" class="lbtn" style="padding:5px 12px; border-radius:6px; border:1px solid #475569; background:#1e293b; color:#fff; cursor:pointer;">🇵🇰 اردو</button>
        <button onclick="startDictation()" style="padding:5px 14px; border-radius:6px; border:none; background:#2563eb; color:white; font-weight:bold; cursor:pointer; margin-left:auto;">🎙️ বলুন</button>
        <button onclick="stopDictation()" style="padding:5px 12px; border-radius:6px; border:none; background:#dc2626; color:white; font-weight:bold; cursor:pointer;">⏹️ থামুন</button>
        <button onclick="copyText()" style="padding:5px 12px; border-radius:6px; border:none; background:#f59e0b; color:#000; font-weight:bold; cursor:pointer;">📋 কপি</button>
      </div>
      <textarea id="liveBox" rows="2" placeholder="কথা বলুন, সাথে সাথে এখানে লেখা উঠবে... এরপর কপি চেপে নিচের চ্যাট বক্সে পেস্ট করুন।" style="width:100%; padding:8px; border-radius:6px; border:1px solid #475569; background:#1e293b; color:#fff; font-size:15px; box-sizing:border-box;"></textarea>
      <div id="st" style="font-size:12px; color:#38bdf8; margin-top:4px;">প্রস্তুত</div>
    </div>
    <script>
    let curLang = 'bn-BD', rec = null, finalTxt = '';
    function setLang(l, b) {
      curLang = l;
      document.querySelectorAll('.lbtn').forEach(x => { x.style.background='#1e293b'; x.style.color='#fff'; x.style.borderColor='#475569'; });
      b.style.background='#10b981'; b.style.color='#000'; b.style.borderColor='#10b981';
      document.getElementById('liveBox').dir = (l.startsWith('ar')||l.startsWith('ur')) ? 'rtl' : 'ltr';
    }
    function startDictation() {
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SR) { document.getElementById('st').innerText = 'Chrome/Edge ব্যবহার করুন'; return; }
      finalTxt = document.getElementById('liveBox').value;
      rec = new SR(); rec.lang = curLang; rec.continuous = true; rec.interimResults = true;
      rec.onstart = () => document.getElementById('st').innerText = '🔴 শুনছি... কথা বলুন';
      rec.onresult = (e) => {
        let interim = '';
        for (let i = e.resultIndex; i < e.results.length; ++i) {
          if (e.results[i].isFinal) finalTxt += e.results[i][0].transcript + ' ';
          else interim += e.results[i][0].transcript;
        }
        document.getElementById('liveBox').value = finalTxt + interim;
      };
      rec.start();
    }
    function stopDictation() { if (rec) { rec.stop(); rec = null; document.getElementById('st').innerText = '✅ থামানো হয়েছে'; } }
    function copyText() {
      const box = document.getElementById('liveBox'); box.select(); navigator.clipboard.writeText(box.value);
      document.getElementById('st').innerText = '✅ কপি হয়েছে! নিচের চ্যাট বক্সে Paste (Ctrl+V) করুন।';
    }
    </script>
    '''

    with st.expander("🎙️ লাইভ ভয়েস টাইপিং (বাংলা / English / العربية / اردو)", expanded=True):
        components.html(LIVE_VOICE_WIDGET, height=145)

    col_plus, col_chat = st.columns([1, 13])

    with col_plus:
        with st.popover("➕", help="ফাইল, ছবি বা ভয়েস স্যাম্পল আপলোড করুন"):
            st.markdown("**📎 ফাইল বা ছবি যুক্ত করুন**")
            up_docs = st.file_uploader("PDF, DOCX, TXT, PNG, JPG", type=["pdf", "docx", "txt", "png", "jpg", "jpeg"], accept_multiple_files=True, key="pop_files")
            if up_docs:
                for uf in up_docs:
                    with open(os.path.join(assets_dir, uf.name), "wb") as f:
                        f.write(uf.getbuffer())
                st.success(f"{len(up_docs)}টি ফাইল যুক্ত হয়েছে!")

            st.divider()
            st.markdown("**🎙️ নিজের কণ্ঠ আপলোড (Voice Clone)**")
            up_voice = st.file_uploader("আপনার কণ্ঠ (MP3/WAV)", type=["mp3", "wav", "m4a"], key="pop_voice")
            ref_txt_in = st.text_input("অডিওর লেখা:", key="pop_vtxt")
            if up_voice:
                with open(os.path.join(VOICE_CLONE_DIR, "md_master_voice.wav"), "wb") as f:
                    f.write(up_voice.getbuffer())
                with open(os.path.join(VOICE_CLONE_DIR, "md_master_voice.txt"), "w", encoding="utf-8") as f:
                    f.write(ref_txt_in.strip() or "আসসালামু আলাইকুম।")
                st.success("✅ কণ্ঠ সেভ হয়েছে!")

    with col_chat:
        user_input = st.chat_input("১৫ জনের টিমকে নির্দেশ দিন বা মিটিংয়ে কথা বলুন...")

    final_prompt = quick_prompt or user_input

    if final_prompt:
        st.session_state.messages.append({"role": "user", "content": final_prompt})
        with st.chat_message("user", avatar="🧑‍💼"):
            st.markdown(final_prompt)

        with st.chat_message("assistant", avatar="👑"):
            status_box = st.status("👑 ১৫ জনের বোর্ডরুম টিম আলোচনা ও বিশ্লেষণ করছে...", expanded=True)
            vault_text = read_vault_context(assets_dir)

            research_notes = ""
            if enable_web_research and any(w in final_prompt.lower() for w in ["research", "রিসার্চ", "তথ্য", "খুঁজে", "latest", "market", "competitor", "aaoifi", "islamic"]):
                status_box.write("🌐 Kamrul Hasan (Market Analyst) ইন্টারনেটে রিসার্চ করছেন...")
                research_notes = live_web_search(final_prompt)

            status_box.write("🔄 মাল্টি-API ইঞ্জিন (Gemini ➔ Groq ➔ OpenRouter) দিয়ে প্রসেস হচ্ছে...")

            team_roster_str = "\n".join([f"- {n} ({r}): {d}" for n, r, d in TEAM_MEMBERS])
            system_prompt = (
                f"You represent the 15-Member Executive Boardroom Team reporting to Managing Director Md Maruf Hasan (CSAA) at {selected_name}.\n"
                f"THE 15 TEAM MEMBERS:\n{team_roster_str}\n\n"
                f"CRITICAL RULES:\n"
                f"1. NEVER claim you cannot generate PDF, Word, Excel, images, or videos—our Python backend automatically generates real downloadable PDF (.pdf), Word (.docx), Excel (.xlsx), PNG banners, and MP4 videos.\n"
                f"2. When the MD calls a meeting ('মিটিং', 'meeting', '১৫ জন', 'team'), present structured, sharp inputs from ALL 15 department heads by name and role, followed by CEO Arif Rahman's consolidated action plan.\n"
                f"3. NEVER invent registration links, dates, or fees if not provided. If Ask Before Acting is {ask_before_acting} and a campaign/event lacks a registration link, date, or fee: set action to ASK_CLARIFICATION and ask the MD politely in Bengali.\n"
                f"4. For campaign execution: DELIVER_CAMPAIGN. For video: DELIVER_VIDEO. For boardroom meetings, reports, PDF requests, or analysis: DELIVER_ANALYSIS.\n"
                f"Uploaded Files: {vault_text[:3000] if vault_text else 'None'}.\n"
                f"Web Research: {research_notes if research_notes else 'None'}.\n"
                f"Output ONLY raw valid JSON with keys: thinking_process, action (ASK_CLARIFICATION|DELIVER_CAMPAIGN|DELIVER_VIDEO|DELIVER_ANALYSIS), reply_markdown, fb_draft, li_draft, create_banners (bool), banner_headline, banner_subtext, banner_visual_prompt, video_scenes (list of objects with narration, image_prompt, screen_text, sub_text)."
            )

            convo_payload = [{"role": "system", "content": system_prompt}]
            for m in st.session_state.messages[-8:]:
                convo_payload.append({"role": m["role"], "content": m["content"]})

            raw_resp, used_engine = call_multi_api_waterfall(convo_payload, gemini_key, groq_key, openrouter_key)
            match = re.search(r"\{.*\}", raw_resp, re.DOTALL)

            try:
                agent_out = json.loads(match.group(0) if match else raw_resp)
            except Exception:
                agent_out = {
                    "thinking_process": "১৫ জনের বোর্ডরুম টিম বিষয়টি পর্যালোচনা করেছে।",
                    "action": "DELIVER_ANALYSIS",
                    "reply_markdown": raw_resp if raw_resp else "দুঃখিত ভাইয়া, সব সার্ভার সাময়িক ব্যস্ত—আবার চেষ্টা করো।"
                }

            thinking_txt = agent_out.get("thinking_process", "")
            action_type = agent_out.get("action", "DELIVER_ANALYSIS")
            reply_md = agent_out.get("reply_markdown", "")
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")

            msg_data = {
                "role": "assistant",
                "engine": used_engine,
                "thinking": thinking_txt,
                "content": reply_md
            }

            if action_type == "DELIVER_CAMPAIGN":
                status_box.write("✍️ Nadia (Marketing) ও Shakil (Creative) ড্রাফট ও ব্যানার তৈরি করছেন...")
                fb_d = agent_out.get("fb_draft", "")
                li_d = agent_out.get("li_draft", "")
                msg_data["fb_draft"] = fb_d
                msg_data["li_draft"] = li_d

                if agent_out.get("create_banners", True):
                    fb_img = f"{outputs_dir}/FB_Banner_{ts}.png"
                    li_img = f"{outputs_dir}/LI_Banner_{ts}.png"
                    generate_pro_banner(agent_out.get("banner_visual_prompt", "Corporate Islamic finance seminar"), fb_img, agent_out.get("banner_headline", selected_name), agent_out.get("banner_subtext", ""), "facebook_square", assets_dir)
                    generate_pro_banner(agent_out.get("banner_visual_prompt", "Corporate Islamic finance seminar"), li_img, agent_out.get("banner_headline", selected_name), agent_out.get("banner_subtext", ""), "linkedin_wide", assets_dir)
                    msg_data["images"] = [fb_img, li_img]

                base_out = f"{outputs_dir}/{folder_name}_Campaign_{ts}"
                d_p, p_p, x_p = save_all_deliverables(f"{reply_md}\n\nFACEBOOK DRAFT:\n{fb_d}\n\nLINKEDIN DRAFT:\n{li_d}", base_out, f"{selected_name} — Campaign Package")
                msg_data["docs"] = {"docx": d_p, "pdf": p_p, "xlsx": x_p}

            elif action_type == "DELIVER_VIDEO" and agent_out.get("video_scenes"):
                status_box.write("🎬 Shakil (Video Editor) মোশন ভিডিও রেন্ডার করছেন...")
                v_out = f"{outputs_dir}/Motion_Video_{ts}.mp4"
                build_motion_video(agent_out["video_scenes"], voice_code, v_out, temp_dir, assets_dir, use_my_voice, fish_api_key)
                msg_data["video"] = v_out

            elif action_type == "DELIVER_ANALYSIS":
                status_box.write("📕 Mahmudul Haque (Auditor) PDF, Word ও Excel রিপোর্ট তৈরি করছেন...")
                base_out = f"{outputs_dir}/{folder_name}_Boardroom_Report_{ts}"
                d_p, p_p, x_p = save_all_deliverables(reply_md, base_out, f"{selected_name} — Executive Report")
                msg_data["docs"] = {"docx": d_p, "pdf": p_p, "xlsx": x_p}

            status_box.update(label=f"✅ সম্পন্ন! ({used_engine})", state="complete", expanded=False)

            st.caption(f"⚙️ Active Brain: {used_engine}")
            if thinking_txt:
                with st.expander("💭 Boardroom Thinking & Research Log (১৫ জনের টিমের বিশ্লেষণ)", expanded=False):
                    st.markdown(thinking_txt)
            st.markdown(reply_md)

            if msg_data.get("fb_draft") or msg_data.get("li_draft"):
                c1, c2 = st.columns(2)
                if msg_data.get("fb_draft"):
                    with c1:
                        st.markdown("#### 📘 Facebook Draft")
                        st.code(msg_data["fb_draft"], language="markdown")
                        st.link_button("🌐 Facebook খুলুন", "https://www.facebook.com/", use_container_width=True)
                if msg_data.get("li_draft"):
                    with c2:
                        st.markdown("#### 💼 LinkedIn Draft")
                        st.code(msg_data["li_draft"], language="markdown")
                        st.link_button("🌐 LinkedIn খুলুন", "https://www.linkedin.com/feed/", use_container_width=True)

            if msg_data.get("images"):
                icols = st.columns(2)
                for idx_i, ip in enumerate(msg_data["images"]):
                    icols[idx_i].image(ip, use_container_width=True)
                    with open(ip, "rb") as f:
                        icols[idx_i].download_button("⬇️ ব্যানার ডাউনলোড", f, file_name=os.path.basename(ip), key=f"now_img_{ts}_{idx_i}")

            if msg_data.get("video"):
                st.video(msg_data["video"])
                with open(msg_data["video"], "rb") as f:
                    st.download_button("🎬 ভিডিও ডাউনলোড (.mp4)", f, file_name=os.path.basename(msg_data["video"]), key=f"now_vid_{ts}")

            if msg_data.get("docs"):
                dcols = st.columns(3)
                with open(msg_data["docs"]["pdf"], "rb") as f:
                    dcols[0].download_button("📕 PDF ডাউনলোড (.pdf)", f, file_name=os.path.basename(msg_data["docs"]["pdf"]), key=f"now_p_{ts}")
                with open(msg_data["docs"]["docx"], "rb") as f:
                    dcols[1].download_button("📄 Word ডাউনলোড (.docx)", f, file_name=os.path.basename(msg_data["docs"]["docx"]), key=f"now_d_{ts}")
                with open(msg_data["docs"]["xlsx"], "rb") as f:
                    dcols[2].download_button("📊 Excel ডাউনলোড (.xlsx)", f, file_name=os.path.basename(msg_data["docs"]["xlsx"]), key=f"now_x_{ts}")

            st.session_state.messages.append(msg_data)

# ==========================================
# ট্যাব ২: ডেডিকেটেড ভিডিও এডিটর স্টুডিও
# ==========================================
with tab_video_editor:
    st.subheader("🎬 Brainery Motion Video Editor Studio")
    st.caption("প্রতিটি স্লাইডের স্ক্রিপ্ট, নিজের ছবি বা AI ব্যাকগ্রাউন্ড, ভয়েস ওভার এবং সাইজ নিজেই এডিট করে প্রফেশনাল MP4 ভিডিও বানান।")

    vc1, vc2, vc3 = st.columns(3)
    vid_aspect_label = vc1.selectbox("📐 ভিডিও ফরম্যাট:", ["YouTube / Facebook Landscape (16:9)", "Reels / TikTok / Shorts Vertical (9:16)"])
    vid_aspect = "youtube_hd" if "16:9" in vid_aspect_label else "reels_vertical"
    num_scenes = vc2.number_input("🎞️ স্লাইড / দৃশ্য সংখ্যা:", min_value=2, max_value=8, value=3)
    use_clone_in_editor = vc3.checkbox("🎙️ আমার ক্লোন করা কণ্ঠ ব্যবহার করো", value=use_my_voice, key="ed_clone")

    st.divider()
    edited_scenes = []
    for s_i in range(int(num_scenes)):
        with st.expander(f"🎞️ স্লাইড #{s_i + 1} এডিট করুন", expanded=(s_i == 0)):
            sc_col1, sc_col2 = st.columns([2, 1])
            with sc_col1:
                narration_txt = st.text_area(f"ভয়েসওভার স্ক্রিপ্ট (যা কণ্ঠে শোনা যাবে) — স্লাইড {s_i + 1}:", value="আসসালামু আলাইকুম, ব্রেনারি ই-লার্নিং বিডিতে আপনাকে স্বাগতম।" if s_i == 0 else "", key=f"nar_{s_i}", height=80)
                t_c1, t_c2 = st.columns(2)
                scr_title = t_c1.text_input("স্ক্রিন হেডলাইন:", value=selected_name if s_i == 0 else "", key=f"tit_{s_i}")
                scr_sub = t_c2.text_input("স্ক্রিন সাবটাইটেল:", value="Islamic Finance & Research Excellence" if s_i == 0 else "", key=f"sub_{s_i}")
                ai_bg_prompt = st.text_input("AI ব্যাকগ্রাউন্ড প্রম্পট (ছবি আপলোড না করলে এটি দিয়ে দৃশ্য আঁকবে):", value="Luxury modern Islamic finance studio, deep navy and gold", key=f"prm_{s_i}")
            with sc_col2:
                custom_slide_img = st.file_uploader("নিজের ছবি দিন (ঐচ্ছিক):", type=["png", "jpg", "jpeg"], key=f"cimg_{s_i}")
                saved_custom_path = ""
                if custom_slide_img:
                    saved_custom_path = os.path.join(temp_dir, f"custom_slide_{s_i}_{custom_slide_img.name}")
                    with open(saved_custom_path, "wb") as f:
                        f.write(custom_slide_img.getbuffer())
                    st.image(saved_custom_path, use_container_width=True)

            edited_scenes.append({
                "narration": narration_txt,
                "screen_text": scr_title,
                "sub_text": scr_sub,
                "image_prompt": ai_bg_prompt,
                "custom_image": saved_custom_path
            })

    if st.button("🎬 ফাইনাল ভিডিও রেন্ডার ও তৈরি করুন (Render MP4)", type="primary", use_container_width=True):
        valid_scenes = [s for s in edited_scenes if s["narration"].strip()]
        if not valid_scenes:
            st.error("অন্তত ১টি স্লাইডের ভয়েসওভার স্ক্রিপ্ট লিখুন!")
        else:
            with st.spinner("🎬 ভিডিও এডিটর রেন্ডার করছে (ভয়েস + জুম অ্যানিমেশন + ক্রসফেড)..."):
                ts_v = datetime.now().strftime("%Y%m%d_%H%M%S")
                out_edited_mp4 = f"{outputs_dir}/Edited_Video_{ts_v}.mp4"
                build_motion_video(valid_scenes, voice_code, out_edited_mp4, temp_dir, assets_dir, use_clone_in_editor, fish_api_key, vid_aspect)
                st.success("✅ আপনার এডিট করা ভিডিও সম্পূর্ণ তৈরি!")
                st.video(out_edited_mp4)
                with open(out_edited_mp4, "rb") as f:
                    st.download_button("⬇️ এডিট করা ভিডিও ডাউনলোড করুন (.mp4)", f, file_name=os.path.basename(out_edited_mp4), use_container_width=True)
