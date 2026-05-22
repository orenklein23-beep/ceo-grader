import streamlit as st
import plotly.express as px
import pandas as pd
from analysis import get_ceo_data, grade_ceo, generate_memo

st.set_page_config(page_title="CEO Grader", page_icon="🎩", layout="wide")
st.title("🎩 Buffett CEO Grader")
st.caption("Grade a CEO the way Warren Buffett would — capital allocation, value creation, earnings quality, and skin in the game")

ticker = st.text_input("Enter Ticker", placeholder="e.g. AAPL, MSFT, NOW")
run = st.button("Grade CEO", type="primary")

if run and ticker:
    with st.spinner("Pulling CEO and financial data..."):
        data = get_ceo_data(ticker.upper())
        grades = grade_ceo(data)

    st.divider()

    st.subheader(f"CEO: {data['ceo_name']}")
    st.caption(f"{data['company']} · {data['sector']} · {grades['size'].title()}-cap")

    col1, col2 = st.columns([1, 3])
    with col1:
        grade = grades["grade"]
        color = {"A": "🟢", "B": "🟡", "C": "🟠", "D": "🔴", "F": "⚫"}.get(grade, "⚪")
        st.metric("Buffett Grade", f"{color} {grade}")
        st.metric("Total Score", f"{grades['total']} / 100")

    with col2:
        scores = grades["scores"]
        df = pd.DataFrame(list(scores.items()), columns=["Category", "Score"])
        fig = px.bar(
            df, x="Category", y="Score",
            title="CEO Grade Breakdown (Buffett Framework)",
            color="Score",
            color_continuous_scale="RdYlGn",
            range_y=[0, 25]
        )
        st.plotly_chart(fig, use_container_width=True)

    st.divider()

    st.subheader("📊 Key Metrics")
    col_a, col_b, col_c, col_d = st.columns(4)
    with col_a:
        insider = data.get("insider_ownership")
        st.metric("Insider Ownership %", f"{insider}%" if insider else "N/A")
        insider_dollars = data.get("insider_dollar_value")
        insider_dollar_str = f"${insider_dollars/1e9:.2f}B" if insider_dollars and insider_dollars > 1e9 else f"${insider_dollars/1e6:.1f}M" if insider_dollars else "N/A"
        st.metric("Insider $ Value", insider_dollar_str)
    with col_b:
        pay = data.get("total_pay")
        st.metric("Annual CEO Pay", f"${pay/1e6:.1f}M" if pay else "N/A")
        mcap = data.get("market_cap")
        st.metric("Market Cap", f"${mcap/1e9:.1f}B" if mcap else "N/A")
    with col_c:
        st.metric("Avg ROIC", f"{grades['avg_roic']}%" if grades.get('avg_roic') else "N/A")
        dte = data.get("debt_to_equity")
        st.metric("Debt / Equity", f"{dte}%" if dte else "N/A")
    with col_d:
        buybacks = data.get("buybacks")
        st.metric("Buybacks (TTM)", f"${buybacks/1e9:.1f}B" if buybacks else "N/A")
        eg = data.get("earnings_growth")
        st.metric("Earnings Growth", f"{eg*100:.1f}%" if eg else "N/A")

    st.divider()

    col_left, col_right = st.columns(2)

    with col_left:
        if data["roic_by_year"]:
            roic_df = pd.DataFrame(list(data["roic_by_year"].items()), columns=["Year", "ROIC (%)"])
            fig2 = px.line(roic_df, x="Year", y="ROIC (%)", title="ROIC Over Time", markers=True)
            fig2.update_traces(line_color="#2ecc71")
            st.plotly_chart(fig2, use_container_width=True)

    with col_right:
        if data["eps_by_year"]:
            eps_df = pd.DataFrame(list(data["eps_by_year"].items()), columns=["Year", "EPS ($)"])
            fig3 = px.line(eps_df, x="Year", y="EPS ($)", title="EPS Over Time (Per-Share Value Creation)", markers=True)
            fig3.update_traces(line_color="#3498db")
            st.plotly_chart(fig3, use_container_width=True)

    if data["fcf_by_year"]:
        fcf_df = pd.DataFrame(list(data["fcf_by_year"].items()), columns=["Year", "FCF ($B)"])
        fig4 = px.bar(fcf_df, x="Year", y="FCF ($B)", title="Free Cash Flow Over Time",
                     color="FCF ($B)", color_continuous_scale="Blues")
        st.plotly_chart(fig4, use_container_width=True)

    st.divider()

    st.subheader("🎩 Buffett CEO Assessment Memo")
    with st.spinner("Generating Buffett-style memo..."):
        memo = generate_memo(data, grades)
        st.markdown(memo)