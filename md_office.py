import os
import re
import glob
import json
import time
import base64
import asyncio
import threading
import urllib.parse
import requests
import pandas as pd
from datetime import datetime
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image, ImageDraw, ImageFont
import edge_tts
from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips, CompositeVideoClip
from crewai import Agent, Task, Crew, Process, LLM
from crewai.tools import tool
from docx import Document
from pypdf import PdfReader
from fpdf import FPDF
from duckduckgo_search import DDGS

st.set_page_config(page_title="MD Executive AI Office — 24/7 Cloud Studio", page_icon="👑", layout="wide")

API_KEY = os.environ.get("GEMINI_API_KEY", "")
if not API_KEY:
    with st.sidebar:
        API_KEY = st.text_input("🔑 Gemini API Key দিন:", type="password")
if API_KEY:
    os.environ["GEMINI_API_KEY"] = API_KEY

BASE_DATA_DIR = "/tmp/brainery_office" if os.path.exists("/tmp") and os.name != "nt" else "projects"
VOICE_CLONE_DIR = f"{BASE_DATA_DIR}/voice_clone_vault"
os.makedirs(BASE_DATA_DIR, exist_ok=True)
os.makedirs(VOICE_CLONE_DIR, exist_ok=True)

PROJECTS = {
    "Brainery E-Learning BD": {
        "folder": "1_Brainery_ELearning_BD",
        "context": "Leading Islamic Finance & AAOIFI certification prep platform in Bangladesh (CPSS, CPAAGE), bilingual mock tests (1500 BDT / 15 USD), corporate workshops, WhatsApp: 01516019476."
    },
    "Brainery Digital Madrasah": {
        "folder": "2_Brainery_Digital_Madrasah",
        "context": "Modern online Islamic education academy offering structured Quran, Arabic language, Fiqh, and Shari'ah courses in Bengali and Arabic."
    },
    "Brainery Publications": {
        "folder": "3_Brainery_Publications",
        "context": "Specialized publishing house for Islamic banking, Shari'ah standards, academic research, and professional books in Bangladesh."
    },
    "Institute of Research Network & Consultancy": {
        "folder": "4_Research_Network_Consultancy",
        "context": "Academic research training institute, thesis mentorship, AI research workshops (Elicit), public lectures, and Shari'ah/financial advisory."
    }
}

for p in PROJECTS.values():
    os.makedirs(f"{BASE_DATA_DIR}/{p['folder']}/assets", exist_ok=True)
    os.makedirs(f"{BASE_DATA_DIR}/{p['folder']}/outputs", exist_ok=True)
    os.makedirs(f"{BASE_DATA_DIR}/{p['folder']}/temp_media", exist_ok=True)

JOBS_FILE = f"{BASE_DATA_DIR}/background_jobs.json"

def load_jobs():
    if os.path.exists(JOBS_FILE):
        try:
            with open(JOBS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_job(job_data):
    jobs = load_jobs()
    updated = False
    for i, j in enumerate(jobs):
        if j["id"] == job_data["id"]:
            jobs[i] = job_data
            updated = True
            break
    if not updated:
        jobs.insert(0, job_data)
    with open(JOBS_FILE, "w", encoding="utf-8") as f:
        json.dump(jobs[:30], f, ensure_ascii=False, indent=2)

BENGALI_FONT_PATH = "/tmp/NotoSansBengali-Bold.ttf"
if not os.path.exists(BENGALI_FONT_PATH):
    try:
        r = requests.get("https://github.com/google/fonts/raw/main/ofl/notosansbengali/NotoSansBengali%5Bwdth%2Cwght%5D.ttf", timeout=15)
        if r.status_code == 200:
            with open(BENGALI_FONT_PATH, "wb") as f:
                f.write(r.content)
    except Exception:
        pass

with st.sidebar:
    st.title("👑 MD Executive Office")
    st.caption("Managing Director: Md Maruf Hasan, CSAA")
    st.success("☁️ 24/7 Cloud & Voice Clone Ready")

    selected_name = st.selectbox("প্রতিষ্ঠান (Project) নির্বাচন করুন:", list(PROJECTS.keys()))
    selected_project = PROJECTS[selected_name]
    project_dir = f"{BASE_DATA_DIR}/{selected_project['folder']}"
    assets_dir = f"{project_dir}/assets"
    outputs_dir = f"{project_dir}/outputs"
    temp_dir = f"{project_dir}/temp_media"

    st.divider()
    st.subheader("🎙️ My Voice Clone (নিজের কণ্ঠ)")
    fish_api_key = st.text_input("Fish Audio API Key (ফ্রি):", value=os.environ.get("FISH_API_KEY", ""), type="password")
    ref_audio_file = st.file_uploader("আপনার কণ্ঠের স্যাম্পল দিন (১০–৩০ সেকেন্ড MP3/WAV):", type=["mp3", "wav", "m4a"])
    ref_transcript = st.text_input("ওই অডিওতে যা বলেছেন তা লিখুন (টোন নিখুঁত করতে):", placeholder="যেমন: আসসালামু আলাইকুম, আমি মারুফ হাসান বলছি...")

    saved_voice_path = os.path.join(VOICE_CLONE_DIR, "md_master_voice.wav")
    saved_ref_txt_path = os.path.join(VOICE_CLONE_DIR, "md_master_voice.txt")

    if ref_audio_file is not None:
        with open(saved_voice_path, "wb") as f:
            f.write(ref_audio_file.getbuffer())
        with open(saved_ref_txt_path, "w", encoding="utf-8") as f:
            f.write(ref_transcript.strip() or "আসসালামু আলাইকুম, ব্রেনারি ই-লার্নিং বিডিতে স্বাগতম।")
        st.success("✅ আপনার কণ্ঠ ভল্টে সেভ হয়েছে! সব ভিডিও এখন আপনার টোনে তৈরি হবে।")
    elif os.path.exists(saved_voice_path):
        st.info("🟢 আপনার কণ্ঠ ভল্টে সেভ করা আছে।")

    use_my_voice = st.checkbox("ভিডিওতে আমার ক্লোন করা কণ্ঠ ব্যবহার করো", value=True)
    voice_lang = st.radio("ব্যাকআপ কণ্ঠ ও ভাষা:", ["Bengali Male (Pradeep)", "English Male (Andrew)", "Arabic Male (Hamed)"])
    if "Bengali" in voice_lang:
        voice_code = "bn-BD-PradeepNeural"
    elif "Arabic" in voice_lang:
        voice_code = "ar-SA-HamedNeural"
    else:
        voice_code = "en-US-AndrewNeural"

    st.divider()
    st.subheader("📎 ফাইল ভল্ট (বই / লোগো / প্রচ্ছদ)")
    uploaded_files = st.file_uploader("PDF, DOCX, TXT বা ছবি দিন", type=["pdf", "docx", "txt", "png", "jpg", "jpeg"], accept_multiple_files=True)
    if uploaded_files:
        for uf in uploaded_files:
            with open(os.path.join(assets_dir, uf.name), "wb") as f:
                f.write(uf.getbuffer())
        st.success(f"{len(uploaded_files)}টি ফাইল যুক্ত হয়েছে!")

    existing_files = [os.path.basename(f) for f in glob.glob(f"{assets_dir}/*")]
    if existing_files:
        st.caption("ভল্টে থাকা ফাইল: " + ", ".join(existing_files))

def get_smart_font(text: str, size: int = 38):
    if re.search(r"[\u0980-\u09FF]", text) and os.path.exists(BENGALI_FONT_PATH):
        return ImageFont.truetype(BENGALI_FONT_PATH, size)
    fp = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    return ImageFont.truetype(fp, size) if os.path.exists(fp) else ImageFont.load_default()

def generate_pro_banner(prompt: str, save_path: str, headline: str = "", subtext: str = "", banner_type: str = "facebook_square", logo_dir: str = ""):
    size_map = {"facebook_square": (1080, 1080), "linkedin_wide": (1200, 627), "youtube_hd": (1280, 720)}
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
    box_top = int(h * 0.70)
    draw.rectangle([(0, box_top), (w, h)], fill=(10, 22, 42, 225))
    draw.rectangle([(0, box_top), (w, box_top + 6)], fill=(212, 175, 55, 255))

    if headline:
        draw.text((45, box_top + 25), headline[:65], fill=(255, 255, 255, 255), font=get_smart_font(headline, int(w * 0.036)))
    if subtext:
        draw.text((45, box_top + int(h * 0.11)), subtext[:85], fill=(230, 210, 150, 255), font=get_smart_font(subtext, int(w * 0.024)))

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

async def _tts_async(text: str, voice: str, out_mp3: str):
    await edge_tts.Communicate(text, voice).save(out_mp3)

def synthesize_cloned_or_backup_voice(text: str, out_audio_path: str, backup_voice: str, use_clone: bool, f_key: str):
    if use_clone and f_key and os.path.exists(saved_voice_path):
        try:
            with open(saved_voice_path, "rb") as af:
                ref_b64 = base64.b64encode(af.read()).decode("utf-8")
            ref_txt = "আসসালামু আলাইকুম।"
            if os.path.exists(saved_ref_txt_path):
                with open(saved_ref_txt_path, "r", encoding="utf-8") as tf:
                    ref_txt = tf.read().strip()

            payload = {
                "text": text,
                "format": "mp3",
                "references": [{"audio": ref_b64, "text": ref_txt}]
            }
            headers = {
                "Authorization": f"Bearer {f_key.strip()}",
                "Content-Type": "application/json"
            }
            r = requests.post("https://api.fish.audio/v1/tts", json=payload, headers=headers, timeout=45)
            if r.status_code == 200 and len(r.content) > 1000:
                with open(out_audio_path, "wb") as out_f:
                    out_f.write(r.content)
                return True
        except Exception:
            pass
    # ফলব্যাক: ক্রেডিট শেষ বা কী না থাকলে স্ট্যান্ডার্ড ভয়েসে বানাবে
    asyncio.run(_tts_async(text, backup_voice, out_audio_path))
    return False

def build_motion_video(scenes: list, voice: str, out_mp4: str, temp_folder: str, logo_folder: str, use_clone: bool, f_key: str):
    clips = []
    used_clone = False
    for idx, sc in enumerate(scenes):
        img_path = os.path.join(temp_folder, f"scene_{idx}.png")
        aud_path = os.path.join(temp_folder, f"scene_{idx}.mp3")
        generate_pro_banner(sc.get("image_prompt", "Islamic finance studio"), img_path, sc.get("screen_text", ""), sc.get("sub_text", ""), "youtube_hd", logo_folder)
        cloned = synthesize_cloned_or_backup_voice(sc.get("narration", "স্বাগতম।"), aud_path, voice, use_clone, f_key)
        if cloned:
            used_clone = True

        audio_clip = AudioFileClip(aud_path)
        dur = max(audio_clip.duration + 0.5, 4.0)
        img_clip = ImageClip(img_path).set_duration(dur).resize(lambda t: 1 + 0.04 * (t / dur)).set_position(("center", "center"))
        framed = CompositeVideoClip([img_clip], size=(1280, 720)).set_audio(audio_clip)
        if idx > 0:
            framed = framed.crossfadein(0.7)
        clips.append(framed)

    final_video = concatenate_videoclips(clips, method="compose", padding=-0.7)
    final_video.write_videofile(out_mp4, fps=24, codec="libx264", audio_codec="aac", verbose=False, logger=None)
    final_video.close()
    return out_mp4, used_clone

def save_all_document_formats(text: str, base_path: str, title: str):
    docx_p, pdf_p, xlsx_p = f"{base_path}.docx", f"{base_path}.pdf", f"{base_path}.xlsx"
    doc = Document()
    doc.add_heading(title, level=1)
    for line in text.split("\n"):
        doc.add_paragraph(line)
    doc.save(docx_p)

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", size=11)
    for line in text.encode("latin-1", "replace").decode("latin-1").split("\n"):
        pdf.multi_cell(0, 7, txt=line)
    pdf.output(pdf_p)

    rows = [{"Serial": i + 1, "Deliverable": l.strip()} for i, l in enumerate(text.split("\n")) if l.strip()]
    pd.DataFrame(rows).to_excel(xlsx_p, index=False)
    return docx_p, pdf_p, xlsx_p

def run_background_worker(job_id: str, company_name: str, company_ctx: str, folder_name: str, order_text: str, v_lang: str, v_code: str, api_key: str, use_clone: bool, f_key: str):
    os.environ["GEMINI_API_KEY"] = api_key
    a_dir = f"{BASE_DATA_DIR}/{folder_name}/assets"
    o_dir = f"{BASE_DATA_DIR}/{folder_name}/outputs"
    t_dir = f"{BASE_DATA_DIR}/{folder_name}/temp_media"

    job = {
        "id": job_id,
        "company": company_name,
        "order": order_text,
        "status": "⏳ ক্লাউড ব্যাকএন্ডে কাজ চলছে...",
        "started_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "result": "",
        "files": {}
    }
    save_job(job)

    try:
        fast_llm = LLM(model="gemini/gemini-3.8-flash", temperature=0.5, max_retries=5)

        @tool("Read Vault Files")
        def read_vault(q: str) -> str:
            """Reads uploaded files from assets folder."""
            files = glob.glob(f"{a_dir}/*")
            if not files:
                return "No local files."
            out = []
            for fp in files:
                fn = os.path.basename(fp)
                if fn.lower().endswith(".pdf"):
                    r = PdfReader(fp)
                    out.append(f"PDF {fn}:\n" + "\n".join([p.extract_text() or "" for p in r.pages[:10]])[:8000])
                elif fn.lower().endswith(".docx"):
                    d = Document(fp)
                    out.append(f"DOCX {fn}:\n" + "\n".join([p.text for p in d.paragraphs])[:8000])
            return "\n\n".join(out)

        @tool("Web Search")
        def web_search(q: str) -> str:
            """Searches live web."""
            try:
                res = DDGS().text(q, max_results=4)
                return "\n".join([f"{r.get('title')}: {r.get('body')}" for r in res]) if res else "No results."
            except Exception:
                return "Search skipped."

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        is_video = any(k in order_text.lower() for k in ["video", "ভিডিও", "motion", "মোশন", "youtube"])
        is_image = (not is_video) and any(k in order_text.lower() for k in ["image", "banner", "ইমেজ", "ব্যানার", "ছবি"])

        if is_video:
            vid_agent = Agent(role="Video Director Shakil", goal="Output strict JSON for motion video.", backstory=company_ctx, llm=fast_llm, max_iter=3)
            lang_label = "Bengali" if "Bengali" in v_lang else ("Arabic" if "Arabic" in v_lang else "English")
            t_vid = Task(
                description=f"Order: {order_text}. Output ONLY valid JSON: {{\"yt_title\":\"...\",\"yt_description\":\"...\",\"scenes\":[{{\"narration\":\"({lang_label})\",\"image_prompt\":\"English prompt\",\"screen_text\":\"Title\",\"sub_text\":\"Sub\"}}]}} (6-8 scenes).",
                expected_output="Valid JSON", agent=vid_agent
            )
            raw = re.sub(r"^```json|^```|```$", "", str(Crew(agents=[vid_agent], tasks=[t_vid]).kickoff()).strip(), flags=re.MULTILINE).strip()
            parsed = json.loads(raw)
            v_out = f"{o_dir}/Motion_Video_{ts}.mp4"
            _, was_cloned = build_motion_video(parsed.get("scenes", []), v_code, v_out, t_dir, a_dir, use_clone, f_key)
            voice_note = "🎙️ আপনার নিজের ক্লোন করা কণ্ঠে তৈরি" if was_cloned else "🔊 স্ট্যান্ডার্ড ব্যাকআপ কণ্ঠে তৈরি"
            job["result"] = f"✅ **মোশন ভিডিও সম্পন্ন!** ({voice_note})\n**Title:** {parsed.get('yt_title', company_name)}\n{parsed.get('yt_description', '')}"
            job["files"] = {"video": v_out}

        elif is_image:
            designer = Agent(role="Designer Shakil", goal="Output JSON list of banners.", backstory=company_ctx, llm=fast_llm, max_iter=2)
            t_img = Task(
                description=f"Order: {order_text}. Output ONLY valid JSON list (2-3 items): [{{\"image_prompt\":\"...\",\"headline\":\"...\",\"subtext\":\"...\",\"banner_type\":\"facebook_square\"}}]",
                expected_output="Valid JSON", agent=designer
            )
            raw = re.sub(r"^```json|^```|```$", "", str(Crew(agents=[designer], tasks=[t_img]).kickoff()).strip(), flags=re.MULTILINE).strip()
            items = json.loads(raw)
            imgs = []
            for i, it in enumerate(items):
                p = f"{o_dir}/Banner_{ts}_{i+1}.png"
                generate_pro_banner(it.get("image_prompt", order_text), p, it.get("headline", ""), it.get("subtext", ""), it.get("banner_type", "facebook_square"), a_dir)
                imgs.append(p)
            job["result"] = f"✅ **{len(imgs)}টি ব্যানার তৈরি সম্পন্ন!**"
            job["files"] = {"images": imgs}

        else:
            strategist = Agent(role="CEO Arif & Research Head Dr. Hasan", goal="Produce exhaustive final project.", backstory=company_ctx, tools=[read_vault, web_search], llm=fast_llm, max_iter=4)
            polisher = Agent(role="Marketing Head Nadia & Auditor Mahmud", goal="Polish Bengali FB & English LinkedIn drafts.", backstory="QA & Marketing.", llm=fast_llm, max_iter=2)
            t1 = Task(description=f"Order: '{order_text}'. Produce thorough deliverable.", expected_output="Detailed draft.", agent=strategist)
            t2 = Task(description="Refine and format final deliverable.", expected_output="Final output.", agent=polisher)
            res = str(Crew(agents=[strategist, polisher], tasks=[t1, t2], process=Process.sequential).kickoff())
            base_out = f"{o_dir}/{folder_name}_{ts}"
            d_p, p_p, x_p = save_all_document_formats(res, base_out, f"{company_name} — Final Deliverable")
            job["result"] = res
            job["files"] = {"docx": d_p, "pdf": p_p, "xlsx": x_p}

        job["status"] = "✅ সম্পন্ন (Completed)"
    except Exception as e:
        job["status"] = f"❌ এরর: {e}"
    save_job(job)

st.header(f"👑 {selected_name} — 24/7 Cloud MD Command Center")
st.caption("অর্ডার দিয়ে ল্যাপটপ শাটডাউন ও নেট অফ করে চলে গেলেও ক্লাউড ব্যাকএন্ডে আপনার এজেন্টরা কাজ শেষ করে রাখবে।")

st.subheader("🎙️ রিয়েল-টাইম লাইভ ভয়েস ডিকোডার (কথা বলুন, সাথে সাথে নিচে লেখা উঠবে)")

live_voice_html = """
<div style="background:#0f172a; padding:16px; border-radius:12px; border:1px solid #334155; color:white; font-family:sans-serif;">
  <div style="display:flex; gap:8px; margin-bottom:12px; flex-wrap:wrap; align-items:center;">
    <span style="font-size:14px; color:#94a3b8; margin-right:6px;">ভাষা নির্বাচন:</span>
    <button id="lang_bn" onclick="setLang('bn-BD', this)" class="lbtn active" style="padding:7px 14px; border-radius:8px; border:1px solid #10b981; background:#10b981; color:#000; font-weight:bold; cursor:pointer;">🇧🇩 বাংলা</button>
    <button id="lang_en" onclick="setLang('en-US', this)" class="lbtn" style="padding:7px 14px; border-radius:8px; border:1px solid #475569; background:#1e293b; color:#fff; cursor:pointer;">🇺🇸 English</button>
    <button id="lang_ar" onclick="setLang('ar-SA', this)" class="lbtn" style="padding:7px 14px; border-radius:8px; border:1px solid #475569; background:#1e293b; color:#fff; cursor:pointer;">🇸🇦 العربية</button>
    <button id="lang_ur" onclick="setLang('ur-PK', this)" class="lbtn" style="padding:7px 14px; border-radius:8px; border:1px solid #475569; background:#1e293b; color:#fff; cursor:pointer;">🇵🇰 اردو</button>
  </div>

  <div style="display:flex; gap:10px; margin-bottom:10px; flex-wrap:wrap;">
    <button id="btnStart" onclick="startDictation()" style="padding:10px 18px; border-radius:8px; border:none; background:#2563eb; color:white; font-weight:bold; cursor:pointer;">🎙️ বলা শুরু করুন (Start Live)</button>
    <button id="btnStop" onclick="stopDictation()" style="padding:10px 16px; border-radius:8px; border:none; background:#dc2626; color:white; font-weight:bold; cursor:pointer;">⏹️ থামুন</button>
    <button onclick="copyToOrder()" style="padding:10px 16px; border-radius:8px; border:none; background:#f59e0b; color:#000; font-weight:bold; cursor:pointer;">📋 লেখা কপি করুন</button>
    <button onclick="clearBox()" style="padding:10px 14px; border-radius:8px; border:1px solid #475569; background:transparent; color:#cbd5e1; cursor:pointer;">🗑️ মুছুন</button>
  </div>

  <div id="status" style="font-size:13px; color:#38bdf8; margin-bottom:6px;">স্ট্যাটাস: প্রস্তুত (ভাষা সিলেক্ট করে 'বলা শুরু করুন' চাপুন)</div>
  <textarea id="liveBox" rows="3" placeholder="আপনি যা বলবেন, সাথে সাথে এখানে লাইভ টাইপ হতে থাকবে..." style="width:100%; padding:10px; border-radius:8px; border:1px solid #475569; background:#1e293b; color:#f8fafc; font-size:16px; box-sizing:border-box;"></textarea>
</div>

<script>
let currentLang = 'bn-BD';
let recognition = null;
let finalTranscript = '';

function setLang(lang, btn) {
  currentLang = lang;
  document.querySelectorAll('.lbtn').forEach(b => {
    b.style.background = '#1e293b';
    b.style.color = '#fff';
    b.style.borderColor = '#475569';
  });
  btn.style.background = '#10b981';
  btn.style.color = '#000';
  btn.style.borderColor = '#10b981';
  document.getElementById('liveBox').dir = (lang.startsWith('ar') || lang.startsWith('ur')) ? 'rtl' : 'ltr';
  document.getElementById('status').innerText = 'ভাষা নির্বাচিত: ' + btn.innerText;
  if (recognition) { stopDictation(); startDictation(); }
}

function startDictation() {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    document.getElementById('status').innerText = '⚠️ এই ব্রাউজারে লাইভ ভয়েস সাপোর্ট নেই, Chrome বা Edge ব্যবহার করুন।';
    return;
  }
  finalTranscript = document.getElementById('liveBox').value;
  if (finalTranscript && !finalTranscript.endsWith(' ')) finalTranscript += ' ';

  recognition = new SpeechRecognition();
  recognition.lang = currentLang;
  recognition.continuous = true;
  recognition.interimResults = true;

  recognition.onstart = () => {
    document.getElementById('status').innerText = '🔴 শুনছি... কথা বলুন, নিচে লাইভ লেখা উঠছে';
  };
  recognition.onresult = (event) => {
    let interim = '';
    for (let i = event.resultIndex; i < event.results.length; ++i) {
      if (event.results[i].isFinal) {
        finalTranscript += event.results[i][0].transcript + ' ';
      } else {
        interim += event.results[i][0].transcript;
      }
    }
    document.getElementById('liveBox').value = finalTranscript + interim;
  };
  recognition.onerror = (e) => {
    document.getElementById('status').innerText = '⚠️ মাইক্রোফোন অনুমতি দিন (' + e.error + ')';
  };
  recognition.start();
}

function stopDictation() {
  if (recognition) {
    recognition.stop();
    recognition = null;
    document.getElementById('status').innerText = '✅ থামানো হয়েছে। এবার "লেখা কপি করুন" চেপে নিচের অর্ডার বক্সে পেস্ট করুন।';
  }
}

function copyToOrder() {
  const box = document.getElementById('liveBox');
  box.select();
  navigator.clipboard.writeText(box.value);
  document.getElementById('status').innerText = '✅ কপি হয়েছে! নিচের অর্ডার বক্সে Paste (Ctrl+V) করে অর্ডার দিন।';
}

function clearBox() {
  finalTranscript = '';
  document.getElementById('liveBox').value = '';
}
</script>
"""

components.html(live_voice_html, height=235)

order_input = st.text_area(
    "আপনার অর্ডার (ওপরের লাইভ বক্স থেকে কপি করে এখানে পেস্ট করুন অথবা সরাসরি লিখুন):",
    height=95,
    placeholder="যেমন: 'AAOIFI CPSS মক টেস্ট নিয়ে একটি ২ মিনিটের মোশন ভিডিও বানাও'..."
)

if st.button("🚀 ২৪/৭ ক্লাউড এজেন্টদের অর্ডার দিন (পিসি বন্ধ করলেও চলবে)", type="primary"):
    if not API_KEY:
        st.error("দয়া করে সাইডবারে অথবা Streamlit Secrets-এ GEMINI_API_KEY দিন!")
    elif order_input.strip():
        jid = f"JOB_{datetime.now().strftime('%H%M%S')}"
        t = threading.Thread(
            target=run_background_worker,
            args=(jid, selected_name, selected_project["context"], selected_project["folder"], order_input.strip(), voice_lang, voice_code, API_KEY, use_my_voice, fish_api_key),
            daemon=False
        )
        t.start()
        st.success(f"✅ অর্ডার ক্লাউড ব্যাকএন্ডে জমা হয়েছে (ID: {jid})! আপনি এখন ল্যাপটপ শাটডাউন ও নেট অফ করে চলে যেতে পারেন—পরে ঢুকে নিচে ডাউনলোড করতে পারবেন।")

st.divider()

col_h1, col_h2 = st.columns([4, 1])
col_h1.subheader("📋 ক্লাউড এজেন্টদের কাজের স্ট্যাটাস ও ডেলিভারি")
if col_h2.button("🔄 স্ট্যাটাস রিফ্রেশ"):
    st.rerun()

jobs = load_jobs()
if not jobs:
    st.info("এখনো কোনো অর্ডার দেওয়া হয়নি। ওপরের বক্স থেকে অর্ডার দিন!")
else:
    for j in jobs:
        with st.expander(f"{j['status']} | {j['company']} — {j['order'][:60]}... ({j['started_at']})", expanded=("চলছে" in j["status"] or j == jobs[0])):
            if j.get("result"):
                st.markdown(j["result"])
            files = j.get("files", {})
            cols = st.columns(4)
            if files.get("docx") and os.path.exists(files["docx"]):
                with open(files["docx"], "rb") as f:
                    cols[0].download_button("📄 Word (.docx)", f, file_name=os.path.basename(files["docx"]), key=f"d_{j['id']}")
            if files.get("pdf") and os.path.exists(files["pdf"]):
                with open(files["pdf"], "rb") as f:
                    cols[1].download_button("📕 PDF (.pdf)", f, file_name=os.path.basename(files["pdf"]), key=f"p_{j['id']}")
            if files.get("xlsx") and os.path.exists(files["xlsx"]):
                with open(files["xlsx"], "rb") as f:
                    cols[2].download_button("📊 Excel (.xlsx)", f, file_name=os.path.basename(files["xlsx"]), key=f"x_{j['id']}")
            if files.get("video") and os.path.exists(files["video"]):
                st.video(files["video"])
                with open(files["video"], "rb") as f:
                    st.download_button("🎬 Download Video (.mp4)", f, file_name=os.path.basename(files["video"]), key=f"v_{j['id']}")
            if files.get("images"):
                icols = st.columns(min(len(files["images"]), 3))
                for idx_i, ip in enumerate(files["images"]):
                    if os.path.exists(ip):
                        icols[idx_i % 3].image(ip, use_container_width=True)
