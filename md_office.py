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
from duckduckgo_search import DDGS

st.set_page_config(page_title="Brainery Agentic AI Studio", page_icon="🧠", layout="wide")

CUSTOM_CSS = '''
<style>
    .block-container { padding-top: 1.5rem; padding-bottom: 6rem; max-width: 960px; }
    .stChatMessage { border-radius: 16px; padding: 14px 18px; margin-bottom: 12px; box-shadow: 0 2px 8px rgba(0,0,0,0.06); }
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
            "content": "আসসালামু আলাইকুম **মারুফ ভাইয়া**! 👋 আমি আপনার **Agentic AI Collaborator**। আমাকে ঠিক যেভাবে আপনি Gemini বা Claude-কে কমান্ড দেন, সেভাবেই বলুন।\n\nআমি আগে আপনার নির্দেশনাটি বিশ্লেষণ করবো, প্রয়োজনে ওয়েব রিসার্চ করবো, আর কোনো তথ্য (যেমন—রেজিস্ট্রেশন লিংক, তারিখ বা ফি) বাকি থাকলে আগে আপনাকে জিজ্ঞেস করে নেব।"
        }
    ]

with st.sidebar:
    st.title("🧠 Brainery Agentic AI")
    st.caption("MD: Md Maruf Hasan, CSAA")
    selected_name = st.selectbox("🏢 ওয়ার্কস্পেস নির্বাচন করুন:", list(PROJECTS.keys()))
    folder_name = PROJECTS[selected_name]
    assets_dir = f"{BASE_DATA_DIR}/{folder_name}/assets"
    outputs_dir = f"{BASE_DATA_DIR}/{folder_name}/outputs"
    temp_dir = f"{BASE_DATA_DIR}/{folder_name}/temp_media"

    st.divider()
    enable_web_research = st.toggle("🌐 লাইভ ওয়েব রিসার্চ চালু রাখুন", value=True)
    ask_before_acting = st.toggle("❓ তথ্য অসম্পূর্ণ থাকলে আগে প্রশ্ন করবে", value=True)

    st.divider()
    st.subheader("🎙️ ভয়েস ও মিডিয়া সেটিংস")
    voice_lang = st.selectbox("ভিডিওর ভাষা:", ["Bengali Male (Pradeep)", "English Male (Andrew)", "Arabic Male (Hamed)"])
    voice_code = "bn-BD-PradeepNeural" if "Bengali" in voice_lang else ("ar-SA-HamedNeural" if "Arabic" in voice_lang else "en-US-AndrewNeural")
    fish_api_key = st.text_input("Fish Audio Key (ভয়েস ক্লোন):", value=os.environ.get("FISH_API_KEY", ""), type="password")
    use_my_voice = st.checkbox("নিজের ক্লোন করা কণ্ঠ ব্যবহার করো", value=True)

    st.divider()
    if st.button("🧹 নতুন চ্যাট শুরু করুন", use_container_width=True):
        st.session_state.messages = [st.session_state.messages[0]]
        st.rerun()

    existing_files = [os.path.basename(f) for f in glob.glob(f"{assets_dir}/*")]
    if existing_files:
        st.caption("📂 সংযুক্ত ফাইলসমূহ:")
        for ef in existing_files:
            st.caption(f"• {ef}")

def live_web_search(query: str) -> str:
    try:
        results = DDGS().text(query, max_results=4)
        if not results:
            return "No live web results found."
        return "\n".join([f"- {r.get('title')}: {r.get('body')}" for r in results])
    except Exception as e:
        return f"Web search skipped: {e}"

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

def call_agentic_brain(messages_history: list) -> str:
    for model_alias in ["openai", "mistral", "llama"]:
        try:
            r = requests.post(
                "https://text.pollinations.ai/",
                headers={"Content-Type": "application/json"},
                json={
                    "messages": messages_history,
                    "model": model_alias,
                    "seed": datetime.now().microsecond
                },
                timeout=70
            )
            if r.status_code == 200 and len(r.text.strip()) > 15:
                return r.text.strip()
        except Exception:
            continue
    return ""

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

def build_motion_video(scenes: list, voice: str, out_mp4: str, temp_folder: str, logo_folder: str, use_clone: bool, f_key: str):
    clips = []
    for idx, sc in enumerate(scenes):
        img_path = os.path.join(temp_folder, f"scene_{idx}.png")
        aud_path = os.path.join(temp_folder, f"scene_{idx}.mp3")
        generate_pro_banner(sc.get("image_prompt", "Islamic finance studio"), img_path, sc.get("screen_text", ""), sc.get("sub_text", ""), "youtube_hd", logo_folder)
        synthesize_voice(sc.get("narration", "স্বাগতম।"), aud_path, voice, use_clone, f_key)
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
    return out_mp4

def save_deliverable_files(content_text: str, base_path: str, title: str):
    docx_p, xlsx_p = f"{base_path}.docx", f"{base_path}.xlsx"
    doc = Document()
    doc.add_heading(title, level=1)
    for line in content_text.split("\n"):
        doc.add_paragraph(line)
    doc.save(docx_p)

    rows = [{"Section": i + 1, "Content": l.strip()} for i, l in enumerate(content_text.split("\n")) if l.strip()]
    pd.DataFrame(rows).to_excel(xlsx_p, index=False)
    return docx_p, xlsx_p

st.markdown(f"### 🧠 {selected_name} — Agentic AI Command Studio")

for idx, msg in enumerate(st.session_state.messages):
    with st.chat_message(msg["role"], avatar="🧠" if msg["role"] == "assistant" else "🧑‍💼"):
        if msg.get("thinking"):
            with st.expander("💭 Agentic Thinking & Research Log (এজেন্টের চিন্তা ও বিশ্লেষণ)", expanded=False):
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
            dcols = st.columns(2)
            if os.path.exists(msg["docs"]["docx"]):
                with open(msg["docs"]["docx"], "rb") as f:
                    dcols[0].download_button("📄 Word (.docx)", f, file_name=os.path.basename(msg["docs"]["docx"]), key=f"d_{idx}")
            if os.path.exists(msg["docs"]["xlsx"]):
                with open(msg["docs"]["xlsx"], "rb") as f:
                    dcols[1].download_button("📊 Excel (.xlsx)", f, file_name=os.path.basename(msg["docs"]["xlsx"]), key=f"x_{idx}")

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

with st.expander("🎙️ লাইভ ভয়েস টাইপিং (বাংলা / English / العربية / اردو) ও পেস্ট টুল", expanded=False):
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
    user_input = st.chat_input("Gemini বা Claude-কে যেভাবে কমান্ড দেন, সেভাবেই বলুন...")

if user_input:
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user", avatar="🧑‍💼"):
        st.markdown(user_input)

    with st.chat_message("assistant", avatar="🧠"):
        status_box = st.status("🧠 এজেন্ট চিন্তা ও বিশ্লেষণ করছে...", expanded=True)
        vault_text = read_vault_context(assets_dir)

        research_notes = ""
        if enable_web_research and any(w in user_input.lower() for w in ["research", "রিসার্চ", "তথ্য", "খুঁজে", "latest", "market", "competitor", "aaoifi", "islamic"]):
            status_box.write("🌐 ইন্টারনেট থেকে প্রাসঙ্গিক তথ্য রিসার্চ করা হচ্ছে...")
            research_notes = live_web_search(user_input)

        status_box.write("🤔 নির্দেশনা বিশ্লেষণ ও তথ্য যাচাই করা হচ্ছে...")

        system_prompt = (
            f"You are an autonomous Agentic AI Executive Collaborator for Md Maruf Hasan (CSAA), Managing Director of {selected_name}. "
            f"You must THINK, RESEARCH, ANALYZE, and ACT like a senior chief of staff (like Claude or Gemini). "
            f"CRITICAL RULES: "
            f"1. NEVER invent registration links, URLs, dates, Zoom links, speaker names, or fees if not provided. "
            f"2. If Ask Before Acting is {ask_before_acting} and the user requests a post/campaign/banner/video missing a registration link, date, or fee not yet mentioned in history: set action to ASK_CLARIFICATION and ask politely in Bengali for those exact missing details. "
            f"3. If details are provided OR user says to leave registration link blank OR it is a general research/writing task: set action to DELIVER_CAMPAIGN (for social posts/banners), DELIVER_VIDEO (for video), or DELIVER_ANALYSIS (for research/Q&A). "
            f"Uploaded Files: {vault_text[:3000] if vault_text else 'None'}. "
            f"Web Research: {research_notes if research_notes else 'None'}. "
            f"Output ONLY raw valid JSON with keys: thinking_process, action (ASK_CLARIFICATION|DELIVER_CAMPAIGN|DELIVER_VIDEO|DELIVER_ANALYSIS), reply_markdown, fb_draft, li_draft, create_banners (bool), banner_headline, banner_subtext, banner_visual_prompt, video_scenes (list of objects with narration, image_prompt, screen_text, sub_text)."
        )

        convo_payload = [{"role": "system", "content": system_prompt}]
        for m in st.session_state.messages[-8:]:
            convo_payload.append({"role": m["role"], "content": m["content"]})

        raw_resp = call_agentic_brain(convo_payload)
        match = re.search(r"\{.*\}", raw_resp, re.DOTALL)

        try:
            agent_out = json.loads(match.group(0) if match else raw_resp)
        except Exception:
            agent_out = {
                "thinking_process": "সরাসরি উত্তর বিশ্লেষণ করা হয়েছে।",
                "action": "DELIVER_ANALYSIS",
                "reply_markdown": raw_resp if raw_resp else "দুঃখিত ভাইয়া, সার্ভার সাময়িক ব্যস্ত—আবার বলো।"
            }

        thinking_txt = agent_out.get("thinking_process", "")
        action_type = agent_out.get("action", "DELIVER_ANALYSIS")
        reply_md = agent_out.get("reply_markdown", "")
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")

        msg_data = {
            "role": "assistant",
            "thinking": thinking_txt,
            "content": reply_md
        }

        if action_type == "DELIVER_CAMPAIGN":
            status_box.write("✍️ Facebook ও LinkedIn ড্রাফট এবং ব্যানার তৈরি হচ্ছে...")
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

            base_out = f"{outputs_dir}/{folder_name}_{ts}"
            d_p, x_p = save_deliverable_files(f"FACEBOOK DRAFT:\n{fb_d}\n\nLINKEDIN DRAFT:\n{li_d}", base_out, f"{selected_name} — Campaign")
            msg_data["docs"] = {"docx": d_p, "xlsx": x_p}

        elif action_type == "DELIVER_VIDEO" and agent_out.get("video_scenes"):
            status_box.write("🎬 মোশন ভিডিও রেন্ডার হচ্ছে...")
            v_out = f"{outputs_dir}/Motion_Video_{ts}.mp4"
            build_motion_video(agent_out["video_scenes"], voice_code, v_out, temp_dir, assets_dir, use_my_voice, fish_api_key)
            msg_data["video"] = v_out

        elif action_type == "DELIVER_ANALYSIS" and len(reply_md) > 250:
            base_out = f"{outputs_dir}/{folder_name}_Report_{ts}"
            d_p, x_p = save_deliverable_files(reply_md, base_out, f"{selected_name} — Analysis Report")
            msg_data["docs"] = {"docx": d_p, "xlsx": x_p}

        status_box.update(label="✅ সম্পন্ন!", state="complete", expanded=False)

        if thinking_txt:
            with st.expander("💭 Agentic Thinking & Research Log (এজেন্টের চিন্তা ও বিশ্লেষণ)", expanded=False):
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
            dcols = st.columns(2)
            with open(msg_data["docs"]["docx"], "rb") as f:
                dcols[0].download_button("📄 Word (.docx)", f, file_name=os.path.basename(msg_data["docs"]["docx"]), key=f"now_d_{ts}")
            with open(msg_data["docs"]["xlsx"], "rb") as f:
                dcols[1].download_button("📊 Excel (.xlsx)", f, file_name=os.path.basename(msg_data["docs"]["xlsx"]), key=f"now_x_{ts}")

        st.session_state.messages.append(msg_data)
