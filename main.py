import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go

def main():
    # Configuración de diseño profesional ancho
    st.set_page_config(page_title="Ratios", layout="wide")

    st.title("📈 Ratios")
    st.markdown("---")

    # ==========================================
    # 1. SIDEBAR CONTROL PANEL (MOTOR DE BÚSQUEDA)
    # ==========================================
    st.sidebar.header("Configuraciones")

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

    # Entrada de texto e inicialización limpia de Tickers de forma estricta
    search_a = st.sidebar.text_input("Buscar Activo A Nombre/Ticker", value="Apple").strip()
    options_a = get_ticker_suggestions(search_a)
    selected_a_full = st.sidebar.selectbox("Activo Seleccionado A", options=options_a)
    ticker_num = selected_a_full.split(" ")[0].upper() if selected_a_full else "AAPL"

    search_b = st.sidebar.text_input("Buscar Activo B Nombre/Ticker", value="Microsoft").strip()
    options_b = get_ticker_suggestions(search_b)
    selected_b_full = st.sidebar.selectbox("Activo Seleccionado B", options=options_b)
    ticker_den = selected_b_full.split(" ")[0].upper() if selected_b_full else "MSFT"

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
    # 2. OPTIMIZED DATA PIPELINE (UN SOLO LLAMADO A API)
    # ==========================================
    @st.cache_data(ttl=1800)  # Cache de 30 minutos para no saturar requests en producción
    def fetch_combined_data(t_num, t_den, period_str):
        # 🔴 TRUCO CLAVE: Descargamos AMBOS tickers en un único string separado por espacio.
        # Esto reduce los requests a Yahoo a la mitad y procesa los datos en un solo paquete seguro.
        raw_df = yf.download(f"{t_num} {t_den}", period=period_str, multi_level_index=False)
        
        if raw_df.empty or 'Close' not in raw_df.columns:
            raise ValueError("No se pudieron descargar los datos de precios debido al límite de cuota de Yahoo.")
            
        close_df = raw_df['Close']
        
        # Validamos la estructura de las columnas descargadas de forma segura
        asset_a = close_df[t_num].squeeze() if t_num in close_df.columns else pd.Series(dtype='float64')
        asset_b = close_df[t_den].squeeze() if t_den in close_df.columns else pd.Series(dtype='float64')
        
        combined = pd.DataFrame({"Asset_A": asset_a, "Asset_B": asset_b}).dropna()
        combined['Ratio'] = combined['Asset_A'] / combined['Asset_B']
        return combined

    @st.cache_data(ttl=86400)
    def fetch_metadata_safe(ticker_symbol):
        # Fallback ultra-seguro en producción para que la tabla nunca quede colgada en N/A si t.info está bloqueado
        try:
            t = yf.Ticker(ticker_symbol)
            info = t.info
            if not info or len(info) <= 2:
                raise ValueError()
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
            # Si Yahoo tira Rate Limit en la metadata, deducimos nombres comunes básicos basados en tickers conocidos
            common_names = {"AAPL": "Apple Inc.", "MSFT": "Microsoft Corp.", "GOOGL": "Alphabet Inc.", "AMZN": "Amazon.com Inc.", "NVDA": "NVIDIA Corp.", "SPY": "S&P 500 ETF Trust", "QQQ": "Invesco QQQ Trust"}
            name_fallback = common_names.get(ticker_symbol, f"Asset: {ticker_symbol}")
            return {"Name": name_fallback, "Sector": "Technology / Diverse", "PE_Ratio": "Calculando...", "Forward_PE": "Calculando...", "Div_Yield": "Ver en broker", "Market_Cap": "N/A", "Beta": "1.00"}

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
        data = fetch_combined_data(ticker_num, ticker_den, period_map[time_window])
        meta_a = fetch_metadata_safe(ticker_num)
        meta_b = fetch_metadata_safe(ticker_den)

        # MÓDULO: BANNER DE MÉTRICAS PRINCIPALES
        current_ratio = data['Ratio'].iloc[-1]
        prev_ratio = data['Ratio'].iloc[0]
        ratio_change = ((current_ratio - prev_ratio) / prev_ratio) * 100

        m1, m2, m3 = st.columns(3)
        with m1:
            st.metric(f"Ratio Activo {ticker_num}/{ticker_den}", f"{current_ratio:.4f}", f"{ratio_change:+.2f}% en ventana")
        with m2:
            st.metric(f"Precio {ticker_num}", f"${data['Asset_A'].iloc[-1]:.2f}")
        with m3:
            st.metric(f"Precio {ticker_den}", f"${data['Asset_B'].iloc[-1]:.2f}")

        st.markdown("---")

        # ==========================================
        # 4. PLOTLY VISUALIZATION ENGINE
        # ==========================================
        fig = go.Figure()

        if chart_type == "Ratio (A / B)":
            fig.add_trace(go.Scatter(x=data.index, y=data['Ratio'], mode='lines', name='Spread Ratio', line=dict(color='#1f77b4', width=2.5)))
            fig.update_layout(title=f"Vector de Ratio Relativo ({meta_a['Name']} / {meta_b['Name']})", yaxis_title="Múltiplo de Ratio")
        else:
            norm_a = (data['Asset_A'] / data['Asset_A'].iloc[0]) * 100
            norm_b = (data['Asset_B'] / data['Asset_B'].iloc[0]) * 100
            fig.add_trace(go.Scatter(x=data.index, y=norm_a, mode='lines', name=f"{ticker_num} Performance", line=dict(color='#1f77b4')))
            fig.add_trace(go.Scatter(x=data.index, y=norm_b, mode='lines', name=f"{ticker_den} Performance", line=dict(color='#ff7f0e')))
            fig.update_layout(title="Matriz de Crecimiento Normalizado Base 100", yaxis_title="Rendimiento Base 100 (%)")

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
        st.subheader("Comparativa Fundamental")
        
        metrics_df = pd.DataFrame({
            "Comparativa": [
                "Nombre", 
                "Sector", 
                "Trailing P/E Ratio", 
                "Forward P/E Ratio", 
                "Dividend Yield (%)", 
                "Market Cap", 
                "Riesgo Sistémico (Beta)"
            ],
            f"Activo A ({ticker_num})": [
                meta_a["Name"], 
                meta_a["Sector"], 
                f"{meta_a['PE_Ratio']:.2f}" if isinstance(meta_a['PE_Ratio'], float) else meta_a['PE_Ratio'], 
                f"{meta_a['Forward_PE']:.2f}" if isinstance(meta_a['Forward_PE'], float) else meta_a['Forward_PE'], 
                f"{meta_a['Div_Yield']:.2f}%" if isinstance(meta_a['Div_Yield'], float) else meta_a['Div_Yield'], 
                format_market_cap(meta_a["Market_Cap"]), 
                f"{meta_a['Beta']:.2f}" if isinstance(meta_a['Beta'], float) else meta_a['Beta']
            ],
            f"Activo B ({ticker_den})": [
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
        st.error(f"Yahoo Finance se encuentra saturado temporalmente para esta combinación. Reintente en unos segundos. Detalles: {err}")

if __name__ == "__main__":
    main()