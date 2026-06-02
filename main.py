import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
import requests # 👈 Necesario para los encabezados de simulación de navegador

def main():
    # Set wide professional layout
    st.set_page_config(page_title="Ratios", layout="wide")

    st.title("📈 Ratios")
    st.markdown("---")

    # ==========================================
    # 1. SIDEBAR CONTROL PANEL (MOTOR DE BÚSQUEDA ORIGINAL)
    # ==========================================
    st.sidebar.header("Configuraciones")

    # --- REAL-TIME TICKER SUGGESTION ENGINE ---
    @st.cache_data(ttl=600)  # Cache corto para mejorar la performance al escribir
    def get_ticker_suggestions(query_str):
        if not query_str or len(query_str) < 2:
            return ["AAPL", "MSFT", "SPY", "QQQ", "BTC-USD", "^TNX"] # Fallbacks
        try:
            # Busca las opciones autocompletadas directamente en yfinance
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

    # Flujo de entrada para el Activo A
    search_a = st.sidebar.text_input("Buscar Activo A Nombre/Ticker", value="Apple").strip()
    options_a = get_ticker_suggestions(search_a)
    selected_a_full = st.sidebar.selectbox("Activo Seleccionado A", options=options_a)
    ticker_num = selected_a_full.split(" ")[0] if selected_a_full else "AAPL"

    # Flujo de entrada para el Activo B
    search_b = st.sidebar.text_input("Buscar Activo B Nombre/Ticker", value="Microsoft").strip()
    options_b = get_ticker_suggestions(search_b)
    selected_b_full = st.sidebar.selectbox("Activo Seleccionado B", options=options_b)
    ticker_den = selected_b_full.split(" ")[0] if selected_b_full else "MSFT"

    # Opciones de horizonte temporal y gráficos
    time_window = st.sidebar.selectbox(
        "Tiempo", 
        options=["1 Month", "3 Months", "6 Months", "1 Year", "3 Years", "5 Years", "Max"], 
        index=3
    )
    chart_type = st.sidebar.radio("Visualización", ["Ratio (A / B)", "Performance"])

    period_map = {
        "1 Month": "1mo", "3 Months": "3mo", "6 Months": "6mo", 
        "1 Year": "1y", "3 Years": "3y", "5 Years": "5y", "Max": "max"
    }

    # ==========================================
    # 2. DATA PIPELINE & METADATA EXTRACTION
    # ==========================================
    @st.cache_data(ttl=3600)
    def fetch_financial_data(t_num, t_den, period_str):
        # Creamos una sesión rápida con User-Agent para las descargas de históricos
        session = requests.Session()
        session.headers.update({'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
        
        df_num = yf.download(t_num, period=period_str, multi_level_index=False, session=session)['Close'].squeeze()
        df_den = yf.download(t_den, period=period_str, multi_level_index=False, session=session)['Close'].squeeze()
        
        if isinstance(df_num, pd.DataFrame): df_num = df_num.iloc[:, 0]
        if isinstance(df_den, pd.DataFrame): df_den = df_den.iloc[:, 0]
            
        combined = pd.DataFrame({"Asset_A": df_num, "Asset_B": df_den}).dropna()
        combined['Ratio'] = combined['Asset_A'] / combined['Asset_B']
        return combined

    @st.cache_data(ttl=86400)  # Cache de fundamentales por 24hs
    def fetch_metadata(ticker_symbol):
        try:
            # 🔴 PARCHE ANTI-BLOQUEO: Obligamos a yfinance a usar credenciales de navegador real
            session = requests.Session()
            session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            })
            
            t = yf.Ticker(ticker_symbol, session=session)
            info = t.info
            
            # Si el servidor nos devuelve un diccionario vacío por soft-block, forzamos un error para ir al except
            if not info or len(info) <= 2:
                raise Exception("Yahoo devolvió info incompleta")

            return {
                "Name": info.get("longName", ticker_symbol),
                "Sector": info.get("sector", "N/A"),
                "PE_Ratio": info.get("trailingPE", "N/A"),
                "Forward_PE": info.get("forwardPE", "N/A"),
                "Div_Yield": info.get("dividendYield", 0) * 100 if info.get("dividendYield") else "N/A",
                "Market_Cap": info.get("marketCap", "N/A"),
                "Beta": info.get("beta", "N/A")
            }
        except:
            return {"Name": ticker_symbol, "Sector": "N/A", "PE_Ratio": "N/A", "Forward_PE": "N/A", "Div_Yield": "N/A", "Market_Cap": "N/A", "Beta": "N/A"}

    def format_market_cap(val):
        if isinstance(val, (int, float)):
            if val >= 1e12: return f"${val/1e12:.2f}T"
            if val >= 1e9: return f"${val/1e9:.2f}B"
            return f"${val/1e6:.2f}M"
        return val

    # ==========================================
    # 3. APP EXECUTION LOOP
    # ==========================================
    try:
        # Descarga de datos de precios y metadata de fundamentales
        data = fetch_financial_data(ticker_num, ticker_den, period_map[time_window])
        meta_a = fetch_metadata(ticker_num)
        meta_b = fetch_metadata(ticker_den)

        # MÓDULO: BANNER DE MÉTRICAS PRINCIPALES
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

        st.markdown("---")

        # ==========================================
        # 4. PLOTLY VISUALIZATION ENGINE
        # ==========================================
        fig = go.Figure()

        if chart_type == "Ratio (A / B)":
            fig.add_trace(go.Scatter(x=data.index, y=data['Ratio'], mode='lines', name='Spread Ratio', line=dict(color='#1f77b4', width=2.5)))
            fig.update_layout(title=f"Relative Ratio Spread Vector ({meta_a['Name']} / {meta_b['Name']})", yaxis_title="Ratio Multiple")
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

        st.markdown("---")

        # ==========================================
        # 5. DEEP FUNDAMENTAL COMPARISON TABLE
        # ==========================================
        st.subheader("Comparativa")
        
        # Armamos la estructura de comparación limpia de métricas fundamentales
        metrics_df = pd.DataFrame({
            "Comparativa": [
                "Nombre", 
                "Sector", 
                "Trailing P/E Ratio", 
                "Forward P/E Ratio", 
                "Dividend Yield (%)", 
                "Market Cap", 
                "Systemic Risk (Beta)"
            ],
            f"Asset A ({ticker_num})": [
                meta_a["Name"], 
                meta_a["Sector"], 
                f"{meta_a['PE_Ratio']:.2f}" if isinstance(meta_a['PE_Ratio'], float) else meta_a['PE_Ratio'], 
                f"{meta_a['Forward_PE']:.2f}" if isinstance(meta_a['Forward_PE'], float) else meta_a['Forward_PE'], 
                f"{meta_a['Div_Yield']:.2f}%" if isinstance(meta_a['Div_Yield'], float) else meta_a['Div_Yield'], 
                format_market_cap(meta_a["Market_Cap"]), 
                f"{meta_a['Beta']:.2f}" if isinstance(meta_a['Beta'], float) else meta_a['Beta']
            ],
            f"Asset B ({ticker_den})": [
                meta_b["Name"], 
                meta_b["Sector"], 
                f"{meta_b['PE_Ratio']:.2f}" if isinstance(meta_b['PE_Ratio'], float) else meta_b['PE_Ratio'], 
                f"{meta_b['Forward_PE']:.2f}" if isinstance(meta_b['Forward_PE'], float) else meta_b['Forward_PE'], 
                f"{meta_b['Div_Yield']:.2f}%" if isinstance(meta_b['Div_Yield'], float) else meta_b['Div_Yield'], 
                format_market_cap(meta_b["Market_Cap"]), 
                f"{meta_b['Beta']:.2f}" if isinstance(meta_b['Beta'], float) else meta_b['Beta']
            ]
        })
        
        st.table(metrics_df.set_index("Comparativa"))

    except Exception as err:
        st.error(f"Execution Error. Please check symbol spelling or connection data. Details: {err}")

if __name__ == "__main__":
    main()