import os
import yfinance as yf
import pandas as pd
import numpy as np
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

client = Groq(api_key=os.environ["GROQ_API_KEY"])


def get_ceo_data(ticker: str) -> dict:
    stock = yf.Ticker(ticker)
    info = stock.info
    financials = stock.financials
    cashflow = stock.cashflow
    balance = stock.balance_sheet

    ceo_name = None
    total_pay = None
    officers = info.get("companyOfficers", [])
    for officer in officers:
        title = officer.get("title", "").lower()
        if "chief executive" in title or "ceo" in title:
            ceo_name = officer.get("name")
            total_pay = officer.get("totalPay")
            break

    insider_ownership = info.get("heldPercentInsiders")
    market_cap = info.get("marketCap")
    insider_dollar_value = (insider_ownership * market_cap) if insider_ownership and market_cap else None

    # ROIC by year — try multiple label variants
    roic_by_year = {}
    ebit_labels = ["EBIT", "Operating Income"]
    equity_labels = ["Stockholders Equity", "Total Stockholder Equity", "Common Stock Equity"]
    debt_labels = ["Total Debt", "Long Term Debt"]

    for col in financials.columns:
        year = str(col.year)
        try:
            ebit = None
            for label in ebit_labels:
                if label in financials.index:
                    val = financials.loc[label, col]
                    if val is not None and not np.isnan(float(val)):
                        ebit = float(val)
                        break

            total_equity = 0
            if col in balance.columns:
                for label in equity_labels:
                    if label in balance.index:
                        val = balance.loc[label, col]
                        if val is not None and not np.isnan(float(val)):
                            total_equity = float(val)
                            break

                total_debt = 0
                for label in debt_labels:
                    if label in balance.index:
                        val = balance.loc[label, col]
                        if val is not None and not np.isnan(float(val)):
                            total_debt = float(val)
                            break

            invested_capital = total_equity + total_debt
            if ebit and invested_capital != 0:
                roic = round((ebit / invested_capital) * 100, 1)
                if not np.isnan(roic):
                    roic_by_year[year] = roic
        except:
            continue

    # Fallback: use returnOnEquity from info if no ROIC data
    if not roic_by_year:
        roe = info.get("returnOnEquity")
        if roe:
            roic_by_year["2024"] = round(roe * 100, 1)

    # Revenue by year
    revenue_by_year = {}
    for col in financials.columns:
        year = str(col.year)
        try:
            for label in ["Total Revenue", "Revenue"]:
                if label in financials.index:
                    val = financials.loc[label, col]
                    if val is not None:
                        revenue_by_year[year] = float(val)
                        break
        except:
            continue

    # EPS by year
    eps_by_year = {}
    for col in financials.columns:
        year = str(col.year)
        try:
            ni = None
            for label in ["Net Income", "Net Income Common Stockholders"]:
                if label in financials.index:
                    val = financials.loc[label, col]
                    if val is not None and not np.isnan(float(val)):
                        ni = float(val)
                        break
            shares = info.get("sharesOutstanding")
            if ni and shares:
                eps_by_year[year] = round(ni / shares, 2)
        except:
            continue

    # FCF by year
    fcf_by_year = {}
    for col in cashflow.columns:
        year = str(col.year)
        try:
            op_cf = None
            for label in ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"]:
                if label in cashflow.index:
                    val = cashflow.loc[label, col]
                    if val is not None and not np.isnan(float(val)):
                        op_cf = float(val)
                        break
            capex = 0
            for label in ["Capital Expenditure", "Purchase Of Property Plant And Equipment"]:
                if label in cashflow.index:
                    val = cashflow.loc[label, col]
                    if val is not None and not np.isnan(float(val)):
                        capex = float(val)
                        break
            if op_cf is not None:
                fcf_by_year[year] = round((op_cf + capex) / 1e9, 2)
        except:
            continue

    # Net income by year
    net_income_by_year = {}
    for col in financials.columns:
        year = str(col.year)
        try:
            for label in ["Net Income", "Net Income Common Stockholders"]:
                if label in financials.index:
                    val = financials.loc[label, col]
                    if val is not None and not np.isnan(float(val)):
                        net_income_by_year[year] = round(float(val) / 1e9, 2)
                        break
        except:
            continue

    # Buybacks
    buybacks = None
    try:
        for label in ["Repurchase Of Capital Stock", "Common Stock Repurchased"]:
            if label in cashflow.index:
                val = cashflow.loc[label].iloc[0]
                if val is not None:
                    buybacks = abs(float(val))
                    break
    except:
        buybacks = None

    # Revenue growth
    sorted_years = sorted(revenue_by_year.keys())
    rev_growth_by_year = {}
    for i in range(1, len(sorted_years)):
        curr = sorted_years[i]
        prev = sorted_years[i - 1]
        curr_rev = revenue_by_year[curr]
        prev_rev = revenue_by_year[prev]
        if prev_rev != 0:
            rev_growth_by_year[curr] = round(((curr_rev - prev_rev) / abs(prev_rev)) * 100, 1)

    return {
        "ticker": ticker,
        "company": info.get("longName", ticker),
        "sector": info.get("sector", "N/A"),
        "ceo_name": ceo_name or "N/A",
        "insider_ownership": round(insider_ownership * 100, 2) if insider_ownership else None,
        "insider_dollar_value": insider_dollar_value,
        "market_cap": market_cap,
        "total_pay": total_pay,
        "roic_by_year": roic_by_year,
        "revenue_by_year": revenue_by_year,
        "rev_growth_by_year": rev_growth_by_year,
        "eps_by_year": eps_by_year,
        "fcf_by_year": fcf_by_year,
        "net_income_by_year": net_income_by_year,
        "buybacks": buybacks,
        "earnings_growth": info.get("earningsGrowth"),
        "payout_ratio": info.get("payoutRatio"),
        "debt_to_equity": info.get("debtToEquity"),
    }


def grade_ceo(data: dict) -> dict:
    scores = {}
    market_cap = data.get("market_cap") or 1

    if market_cap > 500e9:
        size = "mega"
    elif market_cap > 50e9:
        size = "large"
    elif market_cap > 10e9:
        size = "mid"
    else:
        size = "small"

    # 1. Capital Allocation (0-25) — ROIC + debt discipline
    roics = [v for v in data["roic_by_year"].values() if v and not np.isnan(v)]
    avg_roic = round(sum(roics) / len(roics), 1) if roics else None
    dte = data.get("debt_to_equity") or 0
    roic_score = 0
    if avg_roic and avg_roic > 25:
        roic_score = 20
    elif avg_roic and avg_roic > 15:
        roic_score = 15
    elif avg_roic and avg_roic > 8:
        roic_score = 8
    else:
        roic_score = 3
    debt_score = 5 if dte < 80 else 3 if dte < 150 else 0
    scores["Capital Allocation"] = min(roic_score + debt_score, 25)

    # 2. Long-term Value Creation (0-25) — EPS growth
    eps_vals = [v for _, v in sorted(data["eps_by_year"].items()) if v is not None]
    if len(eps_vals) >= 2 and eps_vals[0] != 0:
        eps_growth = (eps_vals[-1] - eps_vals[0]) / abs(eps_vals[0]) * 100
        if eps_growth > 100:
            scores["Long-term Value Creation"] = 25
        elif eps_growth > 50:
            scores["Long-term Value Creation"] = 20
        elif eps_growth > 20:
            scores["Long-term Value Creation"] = 14
        elif eps_growth > 0:
            scores["Long-term Value Creation"] = 8
        else:
            scores["Long-term Value Creation"] = 3
    else:
        eg = data.get("earnings_growth") or 0
        if eg > 0.15:
            scores["Long-term Value Creation"] = 20
        elif eg > 0.05:
            scores["Long-term Value Creation"] = 14
        else:
            scores["Long-term Value Creation"] = 8

    # 3. Earnings Quality (0-25) — FCF vs Net Income
    fcf_vals = data.get("fcf_by_year", {})
    ni_vals = data.get("net_income_by_year", {})
    common_years = set(fcf_vals.keys()) & set(ni_vals.keys())
    if common_years:
        ratios = []
        for y in common_years:
            ni = ni_vals[y]
            fcf = fcf_vals[y]
            if ni and ni != 0:
                ratios.append(fcf / ni)
        avg_ratio = sum(ratios) / len(ratios) if ratios else None
        if avg_ratio and avg_ratio >= 1.1:
            scores["Earnings Quality"] = 25
        elif avg_ratio and avg_ratio >= 0.9:
            scores["Earnings Quality"] = 18
        elif avg_ratio and avg_ratio >= 0.7:
            scores["Earnings Quality"] = 10
        else:
            scores["Earnings Quality"] = 4
    else:
        scores["Earnings Quality"] = 12

    # 4. Skin in the Game (0-25)
    insider_dollars = data.get("insider_dollar_value") or 0
    skin_thresholds = {
        "mega":  [500e6, 100e6, 10e6],
        "large": [100e6, 20e6,  5e6],
        "mid":   [20e6,  5e6,   1e6],
        "small": [5e6,   1e6,   500e3],
    }
    t = skin_thresholds[size]
    if insider_dollars > t[0]:
        scores["Skin in the Game"] = 25
    elif insider_dollars > t[1]:
        scores["Skin in the Game"] = 18
    elif insider_dollars > t[2]:
        scores["Skin in the Game"] = 10
    else:
        scores["Skin in the Game"] = 3

    total = sum(scores.values())
    if total >= 85:
        grade = "A"
    elif total >= 70:
        grade = "B"
    elif total >= 55:
        grade = "C"
    elif total >= 40:
        grade = "D"
    else:
        grade = "F"

    return {
        "scores": scores,
        "total": total,
        "grade": grade,
        "avg_roic": avg_roic,
        "size": size
    }


def generate_memo(data: dict, grades: dict) -> str:
    roic_summary = ", ".join([f"{y}: {v}%" for y, v in sorted(data["roic_by_year"].items())])
    eps_summary = ", ".join([f"{y}: ${v}" for y, v in sorted(data["eps_by_year"].items())])
    fcf_summary = ", ".join([f"{y}: ${v}B" for y, v in sorted(data["fcf_by_year"].items())])
    pay_str = f"${data['total_pay']/1e6:.1f}M" if data.get("total_pay") else "N/A"
    insider_str = f"{data['insider_ownership']}%" if data.get("insider_ownership") else "N/A"
    insider_dollars = data.get("insider_dollar_value")
    insider_dollar_str = f"${insider_dollars/1e9:.2f}B" if insider_dollars and insider_dollars > 1e9 else f"${insider_dollars/1e6:.1f}M" if insider_dollars else "N/A"

    prompt = f"""
You are Warren Buffett evaluating the CEO of a company you are considering investing in.
Write a candid, direct assessment of {data['ceo_name']}, CEO of {data['company']} ({data['ticker']}).

Use the quantitative data below but also apply your knowledge of this CEO's reputation, integrity, and track record.
Evaluate them on: capital allocation, long-term value creation, earnings quality, and skin in the game.
Write in Buffett's plain-spoken style — no corporate buzzwords.
End with whether you would trust this CEO with Berkshire's capital: YES / NO / MAYBE.

--- DATA ---
- CEO: {data['ceo_name']}
- Company: {data['company']} ({grades['size']}-cap)
- Sector: {data['sector']}
- Insider Ownership: {insider_str} ({insider_dollar_str} in stock)
- Annual Pay: {pay_str}
- ROIC by Year: {roic_summary}
- EPS by Year: {eps_summary}
- FCF by Year: {fcf_summary}
- Debt to Equity: {data.get('debt_to_equity')}%

--- SCORES ---
- Capital Allocation: {grades['scores']['Capital Allocation']} / 25
- Long-term Value Creation: {grades['scores']['Long-term Value Creation']} / 25
- Earnings Quality: {grades['scores']['Earnings Quality']} / 25
- Skin in the Game: {grades['scores']['Skin in the Game']} / 25
- Total: {grades['total']} / 100
- Grade: {grades['grade']}

--- FORMAT ---
## {data['ticker']} — Buffett CEO Assessment: {grades['grade']}

**Capital Allocation:** ...
**Long-term Value Creation:** ...
**Earnings Quality:** ...
**Skin in the Game:** ...
**Integrity & Character:** (use your knowledge of this CEO)
**Verdict: Would Buffett trust this CEO with Berkshire's capital? YES / NO / MAYBE**
"""

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.4
    )
    return response.choices[0].message.content