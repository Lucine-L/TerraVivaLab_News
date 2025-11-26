import streamlit as st
import feedparser
import google.generativeai as genai
import json
import socket

# ================= 1. 基础配置 =================
st.set_page_config(page_title="TerraViva Lab", page_icon="🌍", layout="wide")
socket.setdefaulttimeout(10)

# ================= 2. Apple Style CSS =================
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
    
    /* 新闻标题 (H3) */
    h3 { 
        font-weight: 600 !important; 
        font-size: 16px !important; 
        line-height: 1.4 !important; 
        margin-bottom: 4px !important;
        padding-top: 0 !important;
        color: #1d1d1f !important;
    }
    
    /* 输入框样式 */
    .stTextInput > div > div > input {
        border-radius: 10px;
        border: 1px solid #d2d2d7;
        padding: 0.5rem 1rem;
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
        border: 1px solid #f2f2f6;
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

# 🔥 核心修改：接收 search_term 参数
def ai_curation(news_items, search_term=""):
    if not news_items: return []
    prompt_data = [{"id": n['id'], "title": n['title'], "summary": n['summary']} for n in news_items]
    
    # 动态构建 Prompt
    if search_term:
        # === 搜索模式 Prompt ===
        focus_instruction = f"""
        【用户正在执行搜索模式】
        用户设定的关键词是：**“{search_term}”**
        
        请仔细检查每一条新闻，筛选出与 **{search_term}** 概念相关的新闻。
        
        评分标准：
        - 强相关 (8-10分)：标题或内容直接讨论了 {search_term}。
        - 弱相关 (5-7分)：内容虽然不直接包含该词，但属于该领域的周边话题。
        - 不相关：请勿入选。
        """
    else:
        # === 默认模式 Prompt (COP/气候) ===
        focus_instruction = """
        【本月默认核心关注】：
        请重点筛选：
        - COP 气候大会 / 巴黎协定 (最高优先级)
        - 全球变暖 / 气候健康
        - 新型能源 / 能源安全
        - 社会设计 / 生物多样性
        """

    prompt = f"""
    你是一个专业主编。请从新闻列表中，严格挑选出 **20-25条** 最有价值的内容。
    
    {focus_instruction}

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

st.title("🌍 TerraViva Lab") 
st.caption("Intelligence Search Engine")

with st.sidebar:
    st.markdown("### 控制台")
    
    # 🔥 新增：搜索框
    search_query = st.text_input("🔍 搜索关键词 (可选)", placeholder="例如：Nuclear Energy, COP29...")
    
    # 按钮文案随状态变化
    btn_label = f"Search: {search_query}" if search_query else "Sync Daily Feed"
    
    if st.button(btn_label, type="secondary"): 
        st.session_state['loading'] = True
        st.session_state['current_query'] = search_query # 记录当前搜了什么
        
        with st.spinner("Connecting to global sources..."):
            raw_news = fetch_all_news()
            
        if not raw_news:
            st.error("⚠️ Network Error.")
        else:
            loading_text = f"Searching for '{search_query}'..." if search_query else "Gemini is analyzing..."
            with st.spinner(loading_text):
                # 把关键词传给 AI
                ai_results = ai_curation(raw_news, search_term=search_query)
            
            if ai_results:
                ai_dict = {item['id']: item for item in ai_results}
                enriched_news = []
                for item in raw_news:
                    if item['id'] in ai_dict:
                        enriched_news.append({**item, **ai_dict[item['id']]})
                
                enriched_news.sort(key=lambda x: x['score'], reverse=True)
                
                # 如果是搜索模式，就不强制分灵感区了，全部按分数显示
                # 如果是默认模式，保持 15+5 的结构
                if search_query:
                    st.session_state['search_results'] = enriched_news
                    st.session_state['mode'] = 'search'
                else:
                    st.session_state['top_stories'] = enriched_news[:15]
                    st.session_state['inspiration'] = enriched_news[15:20]
                    st.session_state['mode'] = 'daily'
                    
                st.success("Synced successfully")
            else:
                st.error("AI 没找到相关新闻，试着换个词？")

# === 结果展示逻辑 ===
if 'mode' in st.session_state:
    
    # 通用渲染函数
    def render_card(item, is_inspiration=False):
        with st.container():
            col1, col2 = st.columns([5, 1])
            with col1:
                st.markdown(f"### [{item['title']}]({item['link']})")
                category_label = "Inspiration" if is_inspiration else item.get('category', 'General')
                st.caption(f"{item['source']} • {category_label}")
                icon = "🎯" if st.session_state['mode'] == 'search' else ("✨" if is_inspiration else "💡")
                st.markdown(f"<span style='color:#48484a; font-size:13px'>{icon} {item['reason']}</span>", unsafe_allow_html=True)
            with col2:
                st.markdown(f"<h3 style='text-align:right; color:#0071e3; font-size:18px !important'>{item['score']}</h3>", unsafe_allow_html=True)

    # 模式 A: 搜索结果展示
    if st.session_state['mode'] == 'search':
        results = st.session_state['search_results']
        st.subheader(f"🔍 '{st.session_state['current_query']}' 搜索结果 ({len(results)})")
        if len(results) == 0:
            st.info("今日新闻源中未发现相关话题。")
        else:
            for item in results:
                render_card(item)

    # 模式 B: 每日日报展示 (默认)
    elif st.session_state['mode'] == 'daily':
        top = st.session_state.get('top_stories', [])
        insp = st.session_state.get('inspiration', [])
        
        st.subheader("今日核心关注")
        tab1, tab2 = st.tabs([f"Top Stories ({len(top)})", f"Inspiration ({len(insp)})"])
        
        with tab1:
            for item in top: render_card(item, False)
        with tab2:
            for item in insp: render_card(item, True)

else:
    st.markdown("""
    <div style='text-align: center; color: #86868b; padding-top: 50px;'>
        <p>输入关键词进行搜索，或直接点击按钮获取日报。</p>
        <p style='font-size: 13px;'>Try: 'Nuclear', 'Solar', 'China'...</p>
    </div>
    """, unsafe_allow_html=True)