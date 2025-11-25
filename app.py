import streamlit as st
import feedparser
import google.generativeai as genai
import json
import socket

# ================= 1. 基础配置 =================
st.set_page_config(page_title="TerraViva Lab", page_icon="🌍", layout="wide")
socket.setdefaulttimeout(10)

# ================= 2. Apple Style CSS (统一修正版) =================
st.markdown("""
<style>
    /* 全局字体 */
    html, body, [class*="css"] {
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
        font-size: 14px; 
        color: #1d1d1f; 
    }
    
    /* 页面大标题 */
    h1 { font-weight: 700 !important; letter-spacing: -0.02em !important; font-size: 2.0rem !important; }
    
    /* 🔥 新闻标题 (H3) - 两个板块现在公用这个样式，绝对统一 */
    h3 { 
        font-weight: 600 !important; 
        font-size: 16px !important; 
        line-height: 1.4 !important; 
        margin-bottom: 4px !important;
        padding-top: 0 !important;
        color: #1d1d1f !important;
    }
    
    /* 按钮 */
    div.stButton > button {
        width: 100%;
        background-color: #000000;
        color: white;
        border: none;
        border-radius: 12px;
        padding: 0.6rem 1rem;
        font-weight: 500;
        font-size: 13px;
        transition: all 0.2s ease;
    }
    div.stButton > button:hover {
        background-color: #333333;
        color: white;
        transform: scale(1.01);
    }

    /* 卡片容器 */
    .stContainer {
        background-color: #ffffff;
        border: 1px solid #f2f2f7;
        border-radius: 12px;
        box-shadow: 0 1px 4px rgba(0,0,0,0.02);
        padding: 1rem;
        transition: box-shadow 0.3s ease;
    }
    .stContainer:hover {
        box-shadow: 0 8px 16px rgba(0,0,0,0.06);
        border-color: transparent;
    }

    /* 链接颜色 */
    a { text-decoration: none; color: #0071e3; font-weight: 600; }
    a:hover { text-decoration: underline; }
    
    .block-container { padding-top: 2rem; }
</style>
""", unsafe_allow_html=True)

# ================= 3. API Key =================
try:
    api_key = st.secrets["GOOGLE_API_KEY"]
    genai.configure(api_key=api_key)
except Exception:
    st.error("❌ 错误：请检查 .streamlit/secrets.toml 配置")
    st.stop()

# ================= 4. 新闻源 =================
RSS_SOURCES = {
    "The Guardian": "https://www.theguardian.com/environment/climate-crisis/rss",
    "NY Times": "https://rss.nytimes.com/services/xml/rss/nyt/Climate.xml",
    "WSJ Business": "https://feeds.a.dj.com/rss/WSJcomUSBusiness.xml",
    "BBC Science": "http://feeds.bbci.co.uk/news/science_and_environment/rss.xml",
    "TechCrunch": "https://techcrunch.com/category/greentech/feed/",
    "The Verge": "https://www.theverge.com/rss/science/index.xml",
    "ScienceDaily": "https://www.sciencedaily.com/rss/matter_energy/materials_science.xml",
    "Dezeen": "https://www.dezeen.com/tag/sustainable-design/feed/",
    "NASA Climate": "https://climate.nasa.gov/news_feed/?Content-Type=rss"
}

# ================= 5. 核心逻辑 =================
def fetch_all_news():
    all_news = []
    id_counter = 1
    progress_bar = st.progress(0)
    total = len(RSS_SOURCES)
    for idx, (name, url) in enumerate(RSS_SOURCES.items()):
        progress_bar.progress((idx + 1) / total)
        try:
            feed = feedparser.parse(url, agent='Mozilla/5.0')
            if not feed.entries: continue
            for entry in feed.entries[:8]: 
                all_news.append({
                    "id": id_counter,
                    "source": name,
                    "title": entry.title,
                    "link": entry.link,
                    "summary": entry.get('summary', '')[:250]
                })
                id_counter += 1
        except Exception: pass
    progress_bar.empty()
    return all_news

def ai_curation(news_items):
    if not news_items: return []
    prompt_data = [{"id": n['id'], "title": n['title'], "summary": n['summary']} for n in news_items]
    prompt = f"""
    你是一个主编。请从新闻列表中，严格挑选出 **25条** 最有价值的内容。
    核心领域：1.科技与可持续 2.气候趋势 3.未来材料 4.未来生活方式
    评分要求 (0-10)：
    - 重大硬核新闻打 8-10 分。
    - 有趣的、边缘的、跨界的、设计类的“弱信号”打 5-7 分。
    返回 JSON 列表: [{{"id": int, "score": int, "reason": "中文点评，一句话", "category": "string"}}]
    数据: {json.dumps(prompt_data)}
    """
    model = genai.GenerativeModel('gemini-2.5-flash')
    try:
        response = model.generate_content(prompt)
        text = response.text
        start = text.find('[')
        end = text.rfind(']') + 1
        if start != -1 and end != -1: return json.loads(text[start:end])
        return []
    except Exception: return []

# ================= 6. UI 展示 =================

st.title("🌍 TerraViva Lab：每日情报站")
st.caption("AI-Powered Intelligence • M4 Pro Optimized")

with st.sidebar:
    st.markdown("### 控制台")
    if st.button("Sync News Feed", type="secondary"): 
        st.session_state['loading'] = True
        with st.spinner("Connecting to global sources..."):
            raw_news = fetch_all_news()
        if not raw_news:
            st.error("⚠️ Network Error.")
        else:
            with st.spinner(f"Gemini is analyzing {len(raw_news)} articles..."):
                ai_results = ai_curation(raw_news)
            
            if ai_results:
                ai_dict = {item['id']: item for item in ai_results}
                enriched_news = []
                for item in raw_news:
                    if item['id'] in ai_dict:
                        enriched_news.append({**item, **ai_dict[item['id']]})
                
                enriched_news.sort(key=lambda x: x['score'], reverse=True)
                st.session_state['top_stories'] = enriched_news[:15]
                st.session_state['inspiration'] = enriched_news[15:20]
                st.success("Synced successfully")
            else:
                st.error("AI Response Error.")

if 'top_stories' in st.session_state:
    top = st.session_state['top_stories']
    insp = st.session_state['inspiration']

    tab1, tab2 = st.tabs([f"Top Stories ({len(top)})", f"Inspiration ({len(insp)})"])

    # 统一的卡片渲染函数，保证样式绝对一致
    def render_card(item, is_inspiration=False):
        with st.container():
            col1, col2 = st.columns([5, 1])
            with col1:
                # 🔥 两个板块统一使用 h3 (###) 渲染标题
                st.markdown(f"### [{item['title']}]({item['link']})")
                
                # 来源和分类
                category_label = "Inspiration" if is_inspiration else item.get('category', 'General')
                st.caption(f"{item['source']} • {category_label}")
                
                # AI 点评 (统一字号)
                icon = "✨" if is_inspiration else "💡"
                st.markdown(f"<span style='color:#48484a; font-size:13px'>{icon} {item['reason']}</span>", unsafe_allow_html=True)
            
            with col2:
                # 分数样式也统一
                st.markdown(f"<h3 style='text-align:right; color:#0071e3; font-size:18px !important'>{item['score']}</h3>", unsafe_allow_html=True)
                if is_inspiration:
                     st.caption("Potential")

    with tab1:
        for item in top:
            render_card(item, is_inspiration=False)

    with tab2:
        for item in insp:
            render_card(item, is_inspiration=True)

else:
    st.markdown("""
    <div style='text-align: center; color: #86868b; padding-top: 50px;'>
        <p>Ready to sync.</p>
        <p style='font-size: 13px;'>Click the sidebar button to start.</p>
    </div>
    """, unsafe_allow_html=True)
    