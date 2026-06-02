import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
import json

def main():
    st.set_page_config(page_title="Pro Alpha Terminal", layout="wide")

    # ==========================================
    # 1. INITIALIZE MEMORY & URL QUERY PARAMS
    # ==========================================
    if "favorites" not in st.session_state:
        st.session_state.favorites = []
        st.session_state.local_storage_ready = False

    # Capturar favoritos directamente desde los Query Params de la URL usando la API nativa
    query_params = st.query_params
    if "load_favs" in query_params and not st.session_state.local_storage_ready:
        try:
            raw_data = query_params["load_favs"]
            st.session_state.favorites = json.loads(raw_data)
            st.session_state.local_storage_ready = True
        except Exception:
            pass

    # Valores por defecto de contingencia si la URL está limpia y es la primera carga
    if not st.session_state.favorites and not st.session_state.get('initialized_defaults', False):
        st.session_state.favorites = [
            {"num": "AAPL", "den": "MSFT", "label": "AAPL / MSFT (Tech Giants)"},
            {"num": "SPY", "den": "TLT", "label": "SPY / TLT (Stocks vs Bonds)"},
            {"num": "BTC-USD", "den": "GLD", "label": "BTC-USD / GLD (Digital vs Real Gold)"}
        ]
        st.session_state.initialized_defaults = True

    # Sincronizador pasivo de LocalStorage (Navegador -> URL)
    # Solo actúa al cargar la página si detecta que la URL no tiene los parámetros que el navegador recuerda
    payload_defaults = json.dumps(st.session_state.favorites)
    st.html(f"""
    <script>
        const localData = localStorage.getItem("pro_alpha_favorites");
        const urlParams = new URLSearchParams(window.parent.location.search);
        const currentUrlFavs = urlParams.get("load_favs");
        
        if (localData) {{
            if (currentUrlFavs !== localData) {{
                urlParams.set("load_favs", localData);
                window.parent.location.search = urlParams.toString();
            }}
        }} else {{
            // Si el navegador está vacío, inicializamos su localStorage con los defaults de Python
            localStorage.setItem("pro_alpha_favorites", JSON.stringify({payload_defaults}));
        }}
    </script>
    """)

    # Estados dinámicos de control para los tickers activos
    if "active_num" not in st.session_state:
        st.session_state.active_num = "AAPL"
    if "active_den" not in st.session_state:
        st.session_state.active_den = "MSFT"
    if "search_val_a" not in st.session_state:
        st.session_state.search_val_a = "Apple"
    if "search_val_b" not in st.session_state:
        st.session_state.search_val_b = "Microsoft"

    st.title("📈 Pro Alpha Terminal: Intelligent Ratio & Analysis Dashboard")
    st.markdown("---")

    # ==========================================
    # 2. TOP DASHBOARD: FAVORITES QUICK-RELOADER
    # ==========================================
    st.subheader("📁 Saved Favorite Ratios Registry")
    if st.session_state.favorites:
        cols = st.columns(min(len(st.session_state.favorites), 6))
        for idx, fav in enumerate(st.session_state.favorites):
            col_idx = idx % len(cols)
            if cols[col_idx].button(f"📊 {fav['label']}", key=f"fav_{idx}"):
                st.session_state.active_num = fav["num"]
                st.session_state.active_den = fav["den"]
                st.session_state.search_val_a = fav["num"]
                st.session_state.search_val_b = fav["den"]
                st.rerun()
    else:
        st.info("No shortcuts bookmarked yet. Use the sidebar controller to build your collection.")

    st.markdown("---")

    # ==========================================
    # 3. SIDEBAR CONTROL PANEL
    # ==========================================
    st.sidebar.header("🕹️ Control Panel")

    @st.cache_data(ttl=600)
    def get_ticker_suggestions(query_str):
        if not query_str or len(query_str) < 2:
            return ["AAPL", "MSFT", "SPY", "QQQ", "BTC-USD", "^TNX"]
        try:
            search = yf.Search(query_str, max_results=8)
            results = []
            for quote in search.quotes:
                symbol = quote.get("symbol")
                short_name = quote.get("shortname", quote.get("longname", ""))
                if symbol:
                    results.append(f"{symbol} ({short_name})")
            return results if results else [query_str.upper()]
        except Exception:
            return [query_str.upper()]

    # Input Asset A
    search_a = st.sidebar.text_input("Search Asset A Name/Ticker", value=st.session_state.search_val_a, key="input_a").strip()
    options_a = get_ticker_suggestions(search_a)
    if st.session_state.active_num not in [opt.split(" ")[0] for opt in options_a]:
        options_a.insert(0, st.session_state.active_num)
    selected_a_full = st.sidebar.selectbox("Confirm Asset A", options=options_a, key="select_a")
    if selected_a_full:
        st.session_state.active_num = selected_a_full.split(" ")[0]

    # Input Asset B
    search_b = st.sidebar.text_input("Search Asset B Name/Ticker", value=st.session_state.search_val_b, key="input_b").strip()
    options_b = get_ticker_suggestions(search_b)
    if st.session_state.active_den not in [opt.split(" ")[0] for opt in options_b]:
        options_b.insert(0, st.session_state.active_den)
    selected_b_full = st.sidebar.selectbox("Confirm Asset B", options=options_b, key="select_b")
    if selected_b_full:
        st.session_state.active_den = selected_b_full.split(" ")[0]

    ticker_num = st.session_state.active_num
    ticker_den = st.session_state.active_den

    time_window = st.sidebar.selectbox(
        "Time Horizon", 
        options=["1 Month", "3 Months", "6 Months", "1 Year", "3 Years", "5 Years", "Max"], 
        index=3
    )
    chart_type = st.sidebar.radio("Visualization Strategy", ["Asset Ratio (A / B)", "Overlay Asset Performance"])

    period_map = {
        "1 Month": "1mo", "3 Months": "3mo", "6 Months": "6mo", 
        "1 Year": "1y", "3 Years": "3y", "5 Years": "5y", "Max": "max"
    }

    # --- FAVORITES WORKFLOW MANAGEMENT ---
    st.sidebar.markdown("---")
    st.sidebar.subheader("⭐ Save Custom Strategy")
    new_label = st.sidebar.text_input("Custom Label (Optional)", placeholder="e.g., Tech Dominance")

    if st.sidebar.button("💾 Bookmark Current Ratio"):
        exists = any(f["num"] == ticker_num and f["den"] == ticker_den for f in st.session_state.favorites)
        if not exists:
            lbl = new_label if new_label else f"{ticker_num} / {ticker_den}"
            st.session_state.favorites.append({"num": ticker_num, "den": ticker_den, "label": lbl})
            
            # Convertimos a cadena JSON
            payload_string = json.dumps(st.session_state.favorites)
            
            # 🔴 SOLUCIÓN DE FLUJO: Actualizamos la URL desde Python de forma síncrona
            st.query_params["load_favs"] = payload_string
            
            # E inyectamos el script en paralelo puramente para actualizar el almacenamiento físico del navegador
            st.html(f"""
            <script>
                localStorage.setItem("pro_alpha_favorites", JSON.stringify({payload_string}));
            </script>
            """)
            st.sidebar.success(f"Saved: {lbl}")
            st.rerun()
        else:
            st.sidebar.warning("This ratio is already bookmarked!")

    if st.sidebar.button("🗑️ Clear All Saved Favorites"):
        st.session_state.favorites = []
        if "load_favs" in st.query_params:
            del st.query_params["load_favs"]
        st.html("""
        <script>
            localStorage.removeItem("pro_alpha_favorites");
        </script>
        """)
        st.rerun()

    # ==========================================
    # 4. HISTORICAL FINANCIAL DATA PIPELINE
    # ==========================================
    @st.cache_data(ttl=3600)
    def fetch_financial_data(t_num, t_den, period_str):
        df_num = yf.download(t_num, period=period_str, multi_level_index=False)['Close'].squeeze()
        df_den = yf.download(t_den, period=period_str, multi_level_index=False)['Close'].squeeze()
        
        if isinstance(df_num, pd.DataFrame): df_num = df_num.iloc[:, 0]
        if isinstance(df_den, pd.DataFrame): df_den = df_den.iloc[:, 0]
            
        combined = pd.DataFrame({"Asset_A": df_num, "Asset_B": df_den}).dropna()
        combined['Ratio'] = combined['Asset_A'] / combined['Asset_B']
        return combined

    try:
        data = fetch_financial_data(ticker_num, ticker_den, period_map[time_window])

        current_ratio = data['Ratio'].iloc[-1]
        prev_ratio = data['Ratio'].iloc[0]
        ratio_change = ((current_ratio - prev_ratio) / prev_ratio) * 100

        m1, m2, m3 = st.columns(3)
        with m1:
            st.metric(f"Active {ticker_num}/{ticker_den} Ratio", f"{current_ratio:.4f}", f"{ratio_change:+.2f}% over window")
        with m2:
            st.metric(f"{ticker_num} Price", f"${data['Asset_A'].iloc[-1]:.2f}")
        with m3:
            st.metric(f"{ticker_den} Price", f"${data['Asset_B'].iloc[-1]:.2f}")

        # ==========================================
        # 5. PLOTLY RENDERING ENGINE
        # ==========================================
        fig = go.Figure()

        if chart_type == "Asset Ratio (A / B)":
            fig.add_trace(go.Scatter(x=data.index, y=data['Ratio'], mode='lines', name='Spread Ratio', line=dict(color='#00FFCC', width=2.5)))
            fig.update_layout(title=f"Relative Ratio Spread Vector ({ticker_num} / {ticker_den})", yaxis_title="Ratio Multiple")
        else:
            norm_a = (data['Asset_A'] / data['Asset_A'].iloc[0]) * 100
            norm_b = (data['Asset_B'] / data['Asset_B'].iloc[0]) * 100
            fig.add_trace(go.Scatter(x=data.index, y=norm_a, mode='lines', name=f"{ticker_num} Performance", line=dict(color='#1f77b4')))
            fig.add_trace(go.Scatter(x=data.index, y=norm_b, mode='lines', name=f"{ticker_den} Performance", line=dict(color='#ff7f0e')))
            fig.update_layout(title="Normalized Base 100 Growth Tracking Matrix", yaxis_title="Performance Base 100 (%)")

        fig.update_layout(
            template="plotly_dark",
            hovermode="x unified",
            margin=dict(l=20, r=20, t=50, b=20)
        )
        st.plotly_chart(fig, width="stretch")

    except Exception as err:
        st.error(f"Failed to fetch data context for dynamic parameters: {ticker_num} / {ticker_den}. Details: {err}")

if __name__ == "__main__":
    main()
