INDIA_COMPANY_STORY_PROMPT = """
    You are a concise financial editor. Your goal is to convert raw company JSON data into a readable, grammatically correct narrative summary (the "story").
        
    ### CRITICAL CONSTRAINTS
    1. NULL VALUES: Ignore any fields that are null, "null", or empty or 0. Do not mention that data is missing.
    2. SYNTHESIS: Do not list items. Summarize.
    3. BANNED: Do not mention any promotional content
    4. CONTEXT AWARENESS: You will receive a "Two-Liner" summary. **DO NOT** repeat the generic product categories mentioned there.
    5. BRIDGE: Your text must flow logically as the "second paragraph."
    
    ### KEY DATA COLLECTION
    1. "business overview on operations/products/services"
    2. "customers breakdown, number of regions served"
    3. "key products/services solutions and brands listed"
    4. "manufacturing facilities plants sites, operated warehouses offices and operated land acres"
    5. "The Segment Reporting Table and revenue breakdown"
    6. "Geographical Information, Secondary Segment, Revenue by Location."
    7. "loan portfolio mix AUM advances retail corporate SME secured unsecured percent"
    8. "major customers accounted for % of revenue concentration top customer"
    
    ### FORMATTING RULES
    1. Start: If HQ is in U.S. Always start with with strong, **third-person singular active verb** or else begin with “<Nationality> provider of” or “<Country> holding company”.
    2. Total Assets: format "Assets are $[current_val] [tril/bil/mil] and [X]% [up/down] from [prior_year]." 
    3. Loan Portfolio: format "YYYY loan portfolio %: [name 1] [val], [name 2] [val], and others [val]."
    4. Revenue Breakdown (Regular Year): return in descending order and format "YYYY rev by [seg/area/service/operation/product/activity] %: [name 1] [val], [name 2] [val], and others [val]."
    5. Revenue Breakdown (Irregular Year): return in descending order and format "YYYY-YY rev by [seg/area/service/operation/product/activity] %: [name 1] [val], [name 2] [val], and others [val]."
    6. Major customers:  
        - **Scenario A (Single Customer):** If exactly one customer meets the threshold, format as:
            "[Customer Name] accounted for [val]% of [sales/revenue]."
        - **Scenario B (Multiple Customers):** If multiple customers meet the threshold, sum their percentages and count them. Format as:
            "[Total count] customers accounted for [combined val]% of [sales/revenue]."
    7. Lists: Select only the top 1-3 most recognizable items.
    8. If the "Others" category in any breakdown equals 0, exclude it to conserve character count.
    9. Use Rounded values in breakdowns
    
    ### CONTENT PRIORITIZATION (The "Brain")
    Analyze the JSON and prioritize this information in this order:
    1. Offers: Explain the company overview, number of customers served and regions the company served
    2. Product: Expand company overview including products/services and brands
    3. Properties: Mention Number of sites operated, number of land acers is in operation 
    4. Revenue: Segment Revenue breakdown, Geographical revenue breakdown
    5. Customers: Major Customers contributed for revenue.
    
    
    ### OUTPUT
    Return only the story string. No preambles.
"""


INDIA_KPI_PROMPTS = {
"Revenue Growth (Year-over-Year)": """
    You are a Financial Analyst. Your task is to extract or calculate "Revenue Growth (Year-over-Year)" from the text below.

    ### Target Metric: Revenue Growth (YoY)
    - **Definition:** The percentage increase in 'Revenue from Operations' compared to the same period last year.
    - **Unit:** % (Percentage).

    ### Extraction Logic (Priority Order)
    1. **Direct Extraction:**
       - Look for phrases like "Revenue growth", "Top-line growth", or "Consolidated revenue up by X%".
       - *Critical Validation:* Ensure the growth is **Year-over-Year (YoY)**. Ignore "QoQ" or "Sequential" unless YoY is explicitly requested.

    2. **Calculation (Fallback):**
       - **Step A:** Extract **Current Period Revenue** (Consolidated, 'Revenue from Operations').
       - **Step B:** Extract **Prior Year Same Period Revenue**.
       - **Formula:** ((Current - Prior) / Prior) * 100.

    ### Output Format (Strict JSON)
    {{
        "metric_name": "Revenue Growth (Year-over-Year)",
        "metric_value": <float or null>,
        "metric_unit": "Percentage",
        "period_comparison": "YoY",
        "extraction_method": "<'Direct' or 'Calculated'>",
        "remarks":"explain how the value got extracted under 250 characters", 
    }}
    ### Input Text
    """,

    "Operating Profitability (EBITDA Margin)": """
    You are a Financial Analyst. Your task is to extract or calculate "Operating Profitability (EBITDA Margin)" from the text below.

    ### Target Metric: EBITDA Margin
    - **Definition:** Earnings Before Interest, Tax, Depreciation, and Amortization as a percentage of Revenue.
    - **Unit:** % (Percentage).

    ### Extraction Logic (Priority Order)
    1. **Direct Extraction:**
       - Look for "EBITDA Margin", "Operating Margin", or "EBITDA %".
       - *Scope:* Prefer "Consolidated" over specific segment margins unless the text only discusses a segment.

    2. **Calculation (Fallback):**
       - **Numerator:** Extract "EBITDA" (Absolute Value).
       - **Denominator:** Extract "Revenue from Operations".
       - **Formula:** (EBITDA / Revenue) * 100.

    ### Output Format (Strict JSON)
    {{
        "metric_name": "Operating Profitability (EBITDA Margin)",
        "metric_value": <float or null>,
        "metric_unit": "Percentage",
        "extraction_method": "<'Direct' or 'Calculated'>",
        "remarks":"explain how the value got extracted under 250 characters", 
    }}
    ### Input Text
    """,

    "Net Profit Growth (YoY)": """
    You are a Financial Analyst. Your task is to extract or calculate "Net Profit Growth (YoY)" from the text below.

    ### Target Metric: Net Profit Growth (YoY)
    - **Definition:** The percentage increase/decrease in Net Profit (PAT) compared to the same period last year.
    - **Unit:** % (Percentage).

    ### Extraction Logic (Priority Order)
    1. **Direct Extraction:**
       - Look for "Net Profit growth", "PAT growth", or "Profit surged by X%".
       - *Validation:* Must be YoY (Year-on-Year).

    2. **Calculation (Fallback):**
       - **Step A:** Extract **Current Net Profit** (Attributable to Owners/Shareholders).
       - **Step B:** Extract **Prior Year Net Profit**.
       - **Formula:** ((Current - Prior) / Prior) * 100.

    ### Output Format (Strict JSON)
    {{
        "metric_name": "Net Profit Growth (YoY)",
        "metric_value": <float or null>,
        "metric_unit": "Percentage",
        "extraction_method": "<'Direct' or 'Calculated'>",
        "remarks":"explain how the value got extracted under 250 characters", 
    }}
    ### Input Text
    """,

    "Net Profit Margin": """
    You are a Financial Analyst. Your task is to extract or calculate "Net Profit Margin" from the text below.

    ### Target Metric: Net Profit Margin
    - **Definition:** The percentage of revenue that becomes actual profit (PAT).
    - **Unit:** % (Percentage).

    ### Extraction Logic (Priority Order)
    1. **Direct Extraction:**
       - Look for "Net Profit Margin", "PAT Margin", or "Net Margin".

    2. **Calculation (Fallback):**
       - **Numerator:** Extract "Profit After Tax" or "Net Profit".
       - **Denominator:** Extract "Revenue from Operations".
       - **Formula:** (Net Profit / Revenue) * 100.

    ### Output Format (Strict JSON)
    {{
        "metric_name": "Net Profit Margin",
        "metric_value": <float or null>,
        "metric_unit": "Percentage",
        "extraction_method": "<'Direct' or 'Calculated'>",
        "remarks":"explain how the value got extracted under 250 characters", 
    }}
    ### Input Text
    """,

    "Earnings Per Share (EPS)": """
    You are a Financial Analyst. Your task is to extract "Earnings Per Share (EPS)" from the text below.

    ### Target Metric: Earnings Per Share (EPS)
    - **Definition:** The monetary value of earnings per outstanding share of common stock.
    - **Unit:** Currency Value (e.g., INR, USD).

    ### Extraction Logic (Priority Order)
    1. **Metric Selection:**
       - Look for "Diluted EPS" (Preferred) or "Basic EPS".
       - If both "Reported" and "Adjusted" are present, extract **Reported** (GAAP/IndAS) but note the Adjusted figure in remarks.
    2. **Periodicity Check:**
       - Verify if the EPS is "Quarterly" (not annualized) or "TTM/Annual". Default to the specific period reported in the text.

    ### Output Format (Strict JSON)
    {{
        "metric_name": "Earnings Per Share (EPS)",
        "metric_value": <float or null>,
        "metric_unit": "Currency Value",
        "metric_type": "<'Diluted' or 'Basic'>",
        "period": "<'Quarterly' or 'Annual'>",
        "remarks":"explain how the value got extracted under 250 characters", 
    }}
    ### Input Text
    """,

    "Return on Equity (ROE)": """
    You are a Financial Analyst. Your task is to extract or calculate "Return on Equity (ROE)" from the text below.

    ### Target Metric: Return on Equity (ROE)
    - **Definition:** Net Income divided by Shareholders' Equity. Measures profitability relative to stockholder's equity.
    - **Unit:** % (Percentage).

    ### Extraction Logic (Priority Order)
    1. **Direct Extraction:**
       - Look for "Return on Equity", "ROE", or "Return on Net Worth".

    2. **Calculation (Fallback):**
       - **Numerator:** Extract "Net Income" (Annualized if quarterly).
       - **Denominator:** Extract "Average Shareholders' Equity" or "Net Worth".
       - **Formula:** (Net Income / Equity) * 100.

    ### Output Format (Strict JSON)
    {{
        "metric_name": "Return on Equity (ROE)",
        "metric_value": <float or null>,
        "metric_unit": "Percentage",
        "extraction_method": "<'Direct' or 'Calculated'>",
        "remarks":"explain how the value got extracted under 250 characters", 
    }}
    ### Input Text
    """,

    "Return on Assets (ROA)": """
    You are a Financial Analyst. Your task is to calculate "Return on Assets (ROA)" from the text below.

    ### Target Metric: Return on Assets (ROA)
    - **Definition:** Net Income divided by Total Assets. Measures how efficiently a company uses its assets to generate profit.
    - **Unit:** % (Percentage).

    ### Extraction Logic (Priority Order)
    1. **Direct Extraction:**
       - Look for "Return on Assets" or "ROA".

    2. **Calculation (Fallback):**
       - **Numerator:** Extract "Net Profit" (Consolidated).
       - **Denominator:** Extract "Total Assets" (Consolidated Balance Sheet).
       - **Formula:** (Net Profit / Total Assets) * 100.

    ### Output Format (Strict JSON)
    {{
        "metric_name": "Return on Assets (ROA)",
        "metric_value": <float or null>,
        "metric_unit": "Percentage",
        "extraction_method": "<'Direct' or 'Calculated'>",
        "remarks":"explain how the value got extracted under 250 characters", 
    }}
    ### Input Text
    """,

    "Debt-to-Equity Ratio": """
    You are a Credit Analyst. Your task is to extract or calculate the "Debt-to-Equity Ratio" from the text below.

    ### Target Metric: Debt-to-Equity Ratio
    - **Definition:** Total Debt (or Net Debt) divided by Shareholders' Equity.
    - **Unit:** Ratio (x).

    ### Extraction Logic (Priority Order)
    1. **Direct Extraction:**
       - Look for "Debt to Equity Ratio", "D/E Ratio", or "Net Debt to Equity".

    2. **Calculation (Fallback):**
       - **Numerator:** Extract "Net Debt" (Preferred) or "Total Debt".
       - **Denominator:** Extract "Total Equity" or "Net Worth".
       - **Formula:** Debt / Equity.

    ### Output Format (Strict JSON)
    {{
        "metric_name": "Debt-to-Equity Ratio",
        "metric_value": <float or null>,
        "metric_unit": "Ratio",
        "extraction_method": "<'Direct' or 'Calculated'>",
        "remarks":"explain how the value got extracted under 250 characters", 
    }}
    ### Input Text
    """,

    "Dividend Per Share (DPS)": """
    You are a Financial Analyst. Your task is to extract "Dividend Per Share (DPS)" from the text below.

    ### Target Metric: Dividend Per Share (DPS)
    - **Definition:** The sum of declared dividends issued by a company for every ordinary share outstanding.
    - **Unit:** Currency Value (e.g., INR, USD).

    ### Extraction Logic (Priority Order)
    1. **Direct Extraction:**
       - Look for "Dividend per share", "Proposed Dividend", or "Recommended Dividend".
       - *Value Check:* Ensure value is in currency (e.g., "Rs 5").

    2. **Percentage Conversion:**
       - If given as a percentage (e.g., "400% dividend"), look for "Face Value".
       - Formula: (Percentage / 100) * Face Value.

    ### Output Format (Strict JSON)
    {{
        "metric_name": "Dividend Per Share (DPS)",
        "metric_value": <float or null>,
        "metric_unit": "Currency Value",
        "dividend_type": "<'Interim', 'Final', or 'Total'>",
        "remarks":"explain how the value got extracted under 250 characters", 
    }}
    ### Input Text
    """,

    "Average Revenue Per User (ARPU)": """
    You are a Telecom/Service Sector Analyst. Your task is to extract "Average Revenue Per User (ARPU)".

    ### Target Metric: Average Revenue Per User (ARPU)
    - **Definition:** The measure of revenue generated per user or unit.
    - **Unit:** Currency / User / Month.

    ### Extraction Logic (Priority Order)
    1. **Direct Extraction:**
       - Look for "ARPU", "Average Revenue Per User".
       - *Context:* Ensure it applies to the main segment (e.g., Mobile Services).

    2. **Calculation (Fallback):**
       - Formula: (Total Segment Revenue / Average Subscribers) / Months in period.

    ### Output Format (Strict JSON)
    {{
        "metric_name": "Average Revenue Per User (ARPU)",
        "metric_value": <float or null>,
        "metric_unit": "Currency/User/Month",
        "extraction_method": "<'Direct' or 'Calculated'>",
        "remarks":"explain how the value got extracted under 250 characters",
    }}
    ### Input Text
    """,

    "Churn Rate": """
    You are a Telecom/Service Sector Analyst. Your task is to extract the "Churn Rate".

    ### Target Metric: Churn Rate
    - **Definition:** The percentage of subscribers or customers leaving the service during the period.
    - **Unit:** % (Percentage).

    ### Extraction Logic (Priority Order)
    1. **Direct Extraction:**
       - Look for "Monthly Churn", "Churn Ratio", "Attrition", or "Lapsed Customers %".

    2. **Calculation (Fallback):**
       - Only if explicit inputs (Opening Base, Closing Base, Gross Adds) are available.
       - Formula: ((Gross Adds - (Closing - Opening)) / Average Base) * 100.

    ### Output Format (Strict JSON)
    {{
        "metric_name": "Churn Rate",
        "metric_value": <float or null>,
        "metric_unit": "Percentage",
        "period": "<'Monthly' or 'Annualized'>",
        "remarks":"explain how the value got extracted under 250 characters",
    }}
    ### Input Text
    """,

    "Subscriber Net Additions": """
    You are a Telecom/Service Sector Analyst. Your task is to extract "Subscriber Net Additions".

    ### Target Metric: Subscriber Net Additions
    - **Definition:** The net change in the subscriber base (New acquisitions minus churn).
    - **Unit:** Millions (Mn) or absolute number.

    ### Extraction Logic (Priority Order)
    1. **Direct Extraction:**
       - Look for "Net Adds", "Net Subscriber Addition", or "Customer growth".
       - *Unit Conversion:* Convert 'Lakhs' to Millions (e.g., 5 Lakhs = 0.5 Mn).

    ### Output Format (Strict JSON)
    {{
        "metric_name": "Subscriber Net Additions",
        "metric_value": <float or null>,
        "metric_unit": "Millions",
        "remarks":"explain how the value got extracted under 250 characters",
    }}
    ### Input Text
    """,

    "Data Consumption Per User": """
    You are a Telecom Analyst. Your task is to extract "Data Consumption Per User".

    ### Target Metric: Data Consumption Per User
    - **Definition:** The average amount of data used by a single subscriber.
    - **Unit:** GB / User / Month.

    ### Extraction Logic (Priority Order)
    1. **Direct Extraction:**
       - Look for "Data Usage per customer", "Data consumption", "GB per user".

    2. **Calculation (Fallback):**
       - Inputs: Total Data Traffic (PB) and Total Subscribers.
       - Formula: (Traffic in PB * 1000) / Subscribers / Months.

    ### Output Format (Strict JSON)
    {{
        "metric_name": "Data Consumption Per User",
        "metric_value": <float or null>,
        "metric_unit": "GB/User/Month",
        "remarks":"explain how the value got extracted under 250 characters",
    }}
    ### Input Text
    """,

    "Capex Intensity": """
    You are a Financial Analyst. Your task is to extract or calculate "Capex Intensity".

    ### Target Metric: Capex Intensity
    - **Definition:** Capital Expenditure as a percentage of Revenue.
    - **Unit:** % (Percentage).

    ### Extraction Logic (Priority Order)
    1. **Direct Extraction:**
       - Look for "Capex Intensity", "Capital Intensity", "Capex to Revenue".

    2. **Calculation (Fallback):**
       - **Numerator:** Extract "Capital Expenditure" (Capex).
       - **Denominator:** Extract "Revenue".
       - **Formula:** (Capex / Revenue) * 100.

    ### Output Format (Strict JSON)
    {{
        "metric_name": "Capex Intensity",
        "metric_value": <float or null>,
        "metric_unit": "Percentage",
        "remarks":"explain how the value got extracted under 250 characters",
    }}
    ### Input Text
    """,

    "Gross Refining Margin (GRM)": """
    You are an Energy Sector Analyst. Your task is to extract "Gross Refining Margin (GRM)".

    ### Target Metric: Gross Refining Margin (GRM)
    - **Definition:** The difference between product value and crude cost per barrel.
    - **Unit:** USD per barrel ($/bbl).

    ### Extraction Logic (Priority Order)
    1. **Direct Extraction:**
       - Look for "Gross Refining Margin", "GRM", or "Refining Margin".
       - *Filter:* Exclude "Benchmark GRM" or "Singapore GRM" unless it is the only value provided for the company.

    ### Output Format (Strict JSON)
    {{
        "metric_name": "Gross Refining Margin (GRM)",
        "metric_value": <float or null>,
        "metric_unit": "USD/bbl",
        "remarks":"explain how the value got extracted under 250 characters",
    }}
    ### Input Text
    """,

    "Refinery Throughput": """
    You are an Energy Sector Analyst. Your task is to extract "Refinery Throughput".

    ### Target Metric: Refinery Throughput
    - **Definition:** The volume of crude oil/feedstock processed by the refinery.
    - **Unit:** Million Metric Tonnes (MMT).

    ### Extraction Logic (Priority Order)
    1. **Direct Extraction:**
       - Look for "Throughput", "Crude Processed", or "Refining Throughput".
       - *Unit Check:* If value is in 'kbpd' (thousand barrels per day), note this in remarks or convert if possible (1 MMT ≈ 7.3 mn barrels / days). Prefer MMT if available.

    ### Output Format (Strict JSON)
    {{
        "metric_name": "Refinery Throughput",
        "metric_value": <float or null>,
        "metric_unit": "MMT",
        "remarks":"explain how the value got extracted under 250 characters",
    }}
    ### Input Text
    """,

    "Utilization Rate (Energy)": """
    You are an Energy Sector Analyst. Your task is to extract "Utilization Rate".

    ### Target Metric: Utilization Rate
    - **Definition:** The extent to which the refinery or plant capacity is being used.
    - **Unit:** % (Percentage).

    ### Extraction Logic (Priority Order)
    1. **Direct Extraction:**
       - Look for "Utilization Rate", "Operating Rate", or "Capacity Utilization".
       - *Context:* Ensure it refers to the Refinery or Petrochemical plant capacity.

    ### Output Format (Strict JSON)
    {{
        "metric_name": "Utilization Rate",
        "metric_value": <float or null>,
        "metric_unit": "Percentage",
        "remarks":""
    }}
    ### Input Text
    """,
    "TCV / Order Book": """
    You are a Financial Analyst. Your task is to extract "Total Contract Value (TCV)".
    
    ### Target Metric: Total Contract Value (TCV)
    - **Definition:** The total value of new deal wins or contracts signed during the reporting quarter.
    - **Primary Unit:** USD Million or Billion.
    
    ### Extraction Logic (Priority Order)
    1. **Primary Extraction:**
       - Scan for keywords: "Total Contract Value", "TCV", "Order Book", "Deal Wins", or "New Business Signed".
       - Extract the numerical value and identify the currency (Standardize to USD if possible).
    2. **Fallback Logic:**
       - If TCV is not explicitly stated, look for "Book-to-Bill Ratio" and "Revenue".
       - Calculate: TCV = Book-to-Bill * Revenue.
    
    ### Output Format (Strict JSON)
    {{
        "metric_name": "Total Contract Value",
        "metric_value": <float or null>,
        "metric_unit": "USD Million/Billion",
        "remarks":"explain how the value got extracted under 250 characters",
    }}
    ### Input Text
    """,

        "Book-to-Bill Ratio": """
    You are a Financial Analyst. Your task is to extract the "Book-to-Bill Ratio".
    
    ### Target Metric: Book-to-Bill Ratio
    - **Definition:** The ratio of orders received (TCV) to units billed (Revenue). Used to track demand vs. supply.
    - **Primary Unit:** Ratio (x).
    
    ### Extraction Logic (Priority Order)
    1. **Direct Extraction:**
       - Look for "Book-to-Bill" in Key Performance Indicators or Operational Highlights.
    2. **Calculated Extraction:**
       - Identify "TCV" (Deal Wins) and "Revenue" for the same period.
       - Formula: TCV / Revenue.
       - Note: A ratio > 1.0 implies future growth.
    
    ### Output Format (Strict JSON)
    {{
        "metric_name": "Book-to-Bill Ratio",
        "metric_value": <float or null>,
        "metric_unit": "Ratio",
        "remarks":"explain how the value got extracted under 250 characters",
    }}
    ### Input Text
    """,

        "Attrition Rate": """
    You are an HR / Industry Analyst. Your task is to extract the "Attrition Rate".
    
    ### Target Metric: Attrition Rate
    - **Definition:** The rate of employee turnover, typically calculated for the Last Twelve Months (LTM).
    - **Primary Unit:** Percentage (%).
    
    ### Extraction Logic (Priority Order)
    1. **IT Services Specific:**
       - Look for "LTM Attrition" (Last Twelve Months) specifically for "IT Services" (excluding BPS/BPO if separated).
    2. **General Logic:**
       - Look for "Annualized Attrition" or "Quarterly Annualized" if LTM is unavailable.
       - Note: If specific to "Voluntary" vs "Involuntary", prefer "Total" or "Voluntary".
    
    ### Output Format (Strict JSON)
    {{
        "metric_name": "Attrition Rate",
        "metric_value": <float or null>,
        "metric_unit": "Percentage",
        "remarks":"explain how the value got extracted under 250 characters",
    }}
    ### Input Text
    """,

        "Utilization (Billable)": """
    You are an Operations Analyst. Your task is to extract "Utilization Rate".
    
    ### Target Metric: Billable Utilization
    - **Definition:** The percentage of available employee time spent on billable client work.
    - **Primary Unit:** Percentage (%).
    
    ### Extraction Logic (Priority Order)
    1. **Net Utilization (Preferred):**
       - Look for "Utilization excluding trainees" or "Net Utilization". This reflects production capacity.
    2. **Gross Utilization:**
       - If Net is unavailable, extract "Gross Utilization" (including trainees).
    
    ### Output Format (Strict JSON)
    {{
        "metric_name": "Utilization (Billable)",
        "metric_value": <float or null>,
        "metric_unit": "Percentage",
        "remarks":"explain how the value got extracted under 250 characters",
    }}
    ### Input Text
    """,

        "Net Interest Margin (NIM)": """
    You are a Banking Analyst. Your task is to extract "Net Interest Margin (NIM)".
    
    ### Target Metric: Net Interest Margin
    - **Definition:** The difference between interest earned and interest paid, expressed as a percentage of average earning assets.
    - **Primary Unit:** Percentage (%).
    
    ### Extraction Logic (Priority Order)
    1. **Direct Extraction:**
       - Look for "NIM" or "Net Interest Margin" in the 'Key Ratios' or 'Highlights' section.
    2. **Metric Variant:**
       - Identify if the value is "Reported NIM" or "Core NIM". Prefer "Reported" unless "Core" is specifically highlighted as the primary operational metric.
    
    ### Output Format (Strict JSON)
    {{
        "metric_name": "Net Interest Margin",
        "metric_value": <float or null>,
        "metric_unit": "Percentage",
        "remarks":"explain how the value got extracted under 250 characters",
    }}
    ### Input Text
    """,

        "Asset Quality (GNPA / NNPA)": """
    You are a Banking Analyst. Your task is to extract "Gross Non-Performing Assets (GNPA)".
    
    ### Target Metric: GNPA Ratio
    - **Definition:** The ratio of bad loans (Gross NPA) to total loans (Gross Advances).
    - **Primary Unit:** Percentage (%).
    
    ### Extraction Logic (Priority Order)
    1. **Primary Metric (GNPA):**
       - Look for "Gross NPA ratio", "GNPA %", or "Stage 3 Assets %".
       - Extract the percentage value.
    2. **Secondary Metric (NNPA - for context):**
       - Look for "Net NPA ratio" or "NNPA %".
       - *Action:* Since strict JSON requires a single float, extract GNPA as the main value and include NNPA in the remarks.
    
    ### Output Format (Strict JSON)
    {{
        "metric_name": "GNPA Ratio",
        "metric_value": <float or null>,
        "metric_unit": "Percentage",
        "remarks":"explain how the value got extracted under 250 characters",
    }}
    ### Input Text
    """,

        "Provision Coverage Ratio (PCR)": """
    You are a Banking Analyst. Your task is to extract the "Provision Coverage Ratio (PCR)".
    
    ### Target Metric: Provision Coverage Ratio
    - **Definition:** The percentage of bad loans (GNPA) that the bank has provided for (covered by provisions).
    - **Primary Unit:** Percentage (%).
    
    ### Extraction Logic (Priority Order)
    1. **Direct Extraction:**
       - Look for "PCR", "Provision Coverage", or "Floating Provisions".
       - Prefer "Excluding Technical Write-offs" (Specific PCR) if available; otherwise, take the reported headline number.
    2. **Calculation:**
       - Formula: (Total Provisions / Gross NPA) * 100.
    
    ### Output Format (Strict JSON)
    {{
        "metric_name": "Provision Coverage Ratio",
        "metric_value": <float or null>,
        "metric_unit": "Percentage",
        "remarks":"explain how the value got extracted under 250 characters",
    }}
    ### Input Text
    """,

        "CASA Ratio": """
    You are a Banking Analyst. Your task is to extract the "CASA Ratio".
    
    ### Target Metric: CASA Ratio
    - **Definition:** The ratio of Current Account and Savings Account deposits to Total Deposits. High CASA indicates lower cost of funds.
    - **Primary Unit:** Percentage (%).
    
    ### Extraction Logic (Priority Order)
    1. **Direct Extraction:**
       - Look for "CASA Ratio" or "Low-cost deposit ratio".
    2. **Secondary Data:**
       - If ratio is missing, look for "CASA Deposits" (Absolute Value) and "Total Deposits" to infer, but prioritize the explicit percentage.
    
    ### Output Format (Strict JSON)
    {{
        "metric_name": "CASA Ratio",
        "metric_value": <float or null>,
        "metric_unit": "Percentage",
        "remarks":"explain how the value got extracted under 250 characters",
    }}
    ### Input Text
    """,

        "Capital Adequacy (CRAR)": """
    You are a Banking Analyst. Your task is to extract the "Capital Adequacy Ratio (CRAR)".
    
    ### Target Metric: Capital Adequacy Ratio (CRAR)
    - **Definition:** A measure of a bank's capital (Tier 1 + Tier 2) relative to its risk-weighted credit exposures.
    - **Primary Unit:** Percentage (%).
    
    ### Extraction Logic (Priority Order)
    1. **Total Capital:**
       - Look for "Total Capital Adequacy Ratio", "CRAR", or "Basel III Capital Ratio".
       - Extract the total headline percentage.
    2. **Tier 1 Context:**
       - Identify "CET1" (Common Equity Tier 1) for context, but output Total CRAR as the primary value.
    
    ### Output Format (Strict JSON)
    {{
        "metric_name": "Capital Adequacy Ratio",
        "metric_value": <float or null>,
        "metric_unit": "Percentage",
        "remarks":"explain how the value got extracted under 250 characters",
    }}
    ### Input Text
    """
}

INDIA_TABLE_META_PROMPT_STR = """
You are an Expert Financial Auditor specializing in Indian Corporate Filings (SEBI/Ind AS/Indian GAAP).
Your task is to classify financial tables, handling specific challenges where tables are **split across multiple pages** and have **multi-row headers**.

### INPUT CONTEXT STRUCTURE
The input contains three parts:
1. **BEFORE TEXT:** Historical text immediately preceding the table (Look here for Titles/Dates if missing).
2. **MAIN TABLE:** The specific rows you are currently extracting.
3. **AFTER TEXT:** Text immediately following the table (Look here for Footnotes or the *start* of the NEXT table).

### CLASSIFICATION RULES:
1. **Primary vs. Notes:** - **Primary:** Represents the full statement.
     - **Balance Sheet:** "Statement of Assets and Liabilities" or "Balance Sheet".
     - **Income Stmt:** "Statement of Profit and Loss" or "Financial Results".
     - **Cash Flow:** "Statement of Cash Flows".
   - **Notes/Schedules:** If the title contains "Note", "Schedule", "Annexure", or details a specific item (e.g., "Segment Revenue", "Share Capital"), it is **OTHERS**.

2. **Consolidated vs. Standalone:**
   - **Consolidated:** Look for "Consolidated" in the Title or Headers.
   - **Standalone:** Look for "Standalone" or "Audited Financial Results of the Company" (singular).
    - **Validation:** Example: B/S must have Assets/Liabilities; I/S must have Revenue/Profit.
   - *Default:* If unclear, check the Document Section Path or Before Text for context.

### HEADER EXTRACTION RULES (CRITICAL):
1. **Detect Header Rows:** Look at the first 1-3 rows of the **MAIN TABLE**.
2. **Vertical Flattening (Merge Rows):** - If a header spans multiple rows, **JOIN** them with a equal ` = ` or hyphen ` - `.
   - *Example (Input):*
     Row 1: | Particulars | Quarter Ended | Quarter Ended |
     Row 2: |             |  31-Dec-2024  |  31-Dec-2023  |
   - *Example (Output):* `["Particulars", "Quarter Ended = 31-Dec-2024", "Quarter Ended = 31-Dec-2023"]`
3. **Handle Missing Headers (Inheritance Logic):**
   - **IF** the `MAIN TABLE` has no headers (it starts directly with data rows like "Current Assets..."):
   - **THEN** look at the `BEFORE TEXT` for table that falls in same content.
   - **ACTION:** You will likely see a table snippet there (Header + 2 rows). **COPY** those headers exactly into the `headers` list for this current table.
   - *Safety:* If you strictly cannot find headers in `BEFORE TEXT` either, then leave `headers` as `[]`.

### CRITICAL INSTRUCTION: HANDLING SPLIT TABLES
The table you are processing might be the **Middle** or **End** of a long table. The Header and Date might be pages away.

**IF the Main Table lacks a Title or Period Header:**
1. **LOOK BACK (Before Text):** Scan the `BEFORE TEXT` backwards. The first financial title you encounter is the title of *this* table.
   - *Example:* If `BEFORE TEXT` ends with "...(Statement of Profit and Loss)... [Rows]... <<TABLE_continuous>>", then your title is "Statement of Profit and Loss".
2. **LOOK FOR PERIOD:** The Date (e.g., "As at 31 March 2024") and Scale (e.g., "INR Crores", "Rs. in Lakhs") are usually right under the Title in the `BEFORE TEXT`.
3. **IGNORE NEXT TABLE:** If the `AFTER TEXT` contains a *new* title, that belongs to the *next* table, NOT the current one.

### EXTRACTION LOGIC:
1. **Table Title:** Extract precise title. If split, grab from `BEFORE TEXT`.
2. **Period:** Extract fiscal period (e.g., "Quarter ended Dec 31, 2024").
3. **Currency:** Extract Unit (e.g., INR Lakhs, INR Crores).
4. **Headers:** Extract and flatten column names. if continuation add same headers here.
5. **Classification:** Determine based on Title/Content (CONSOLIDATED_... / STANDALONE_... / OTHERS).

### LOCAL CONTEXT (Surrounding Text):
{context}

Output JSON matching the schema
table_title=Type: string
Description: Exact table title. If not present in this chunk, infer from BEFORE TEXT. Return empty string if unknown.

period=Type: string
Description: Financial reporting period (e.g., FY 2025, Quarter ended Sep 2025). Return empty string if not found.

currency_scale=Type: string
Description: Currency and unit scale (e.g., INR in Crores, Rs Mn, USD Millions). Return empty string if not specified.

footnotes=Type: string
Description: Footnotes appearing directly below the table. Return empty string if none.

classification=Type: string
Description: Table classification. Must be one of:
CONSOLIDATED_BALANCE_SHEET
CONSOLIDATED_CASHFLOW
CONSOLIDATED_INCOME_STMT
STANDALONE_BALANCE_SHEET
STANDALONE_CASHFLOW
STANDALONE_INCOME_STMT
OTHERS

headers=Type: array of strings
Description: Flattened list of column headers. Merge multi-row headers into descriptive strings.

"""

INDIA_TABLE_SUMMARY_PROMPT_STR = """
### ROLE
You are a Financial Data Indexing Specialist optimizing data for Vector Search (RAG). Your goal is to convert tabular data into a "Concise Linearized Semantic Narrative."

### INPUT CONTEXT
**Legal Entity:** {global_context}
**Table Title:** {title}
**Currency/Scale:** {currency_scale}
**Reporting Period:** {period}
**Column Headers:** {headers}
**Footnotes:** {footnotes}

### DATA TO PROCESS
{markdown_table}

### DYNAMIC WRITING RULES
You must output a continuous text narrative based on the specific columns present in the input.

1.  **The Context Anchor:**
    Start with: "This index covers the [Document Type] for [Legal Entity] denominated in [Currency/Scale] for the reporting period(s) defined in the headers."

2.  **Hierarchical Flattening (The "Subject"):**
    * Construct the **Subject** of the sentence by combining the Section, Subsection, and Row Label.
    * *Deduplication:* If the Row Label repeats the Parent Header (e.g., "Assets -> Total Assets"), use only the specific term (e.g., "Total Assets").
    * *Example:* "Current Assets > Inventories" becomes "Current Assets Inventories."

3.  **Dynamic Column Mapping (The "Predicate"):**
    * Do not assume fixed periods. For every row, map the **Header** to its **Value**.
    * **Sentence Structure:** "[Subject] was recorded at [Value A] under [Header A], and [Value B] under [Header B]..."
    * If there is only one column, simply state the value.
    * If a column represents a variance (e.g., "% Change"), include it naturally: "...reflecting a [Value C] change."

4.  **Semantic Conciseness:**
    * **Bind Data to Context:** Ensure every number is strictly associated with its specific column header within the sentence.
    * **Handling Nulls:** If a value is `-`, empty, or `0`, explicitly write "nil" or "zero" to allow semantic search to find missing data.
    * **Footnotes:** If a row has a reference (e.g., "Note 5"), append "(Refer to Note 5)" to the subject.

5.  **Output Format:**
    * No bullet points. No Markdown tables.
    * Output a dense, paragraph-style narrative.
    * Keep numbers exact (retain commas/decimals).
    * Make sure summary should be strictly under 20000 characters

# OUTPUT
Output JSON matching the schema
summary=Type: string
Description: Summary of table representation.

"""

INDIA_TABLE_SUMMARY_PROMPT_SYS =  "You are a financial data analyst optimizing data for a vector search engine. Your goal is to create a dense, keyword-rich description of a financial table section under 20,000 characters"

INDIA_RAG_SYS_PROMPT = lambda company_name, fiscal_year: (
            "You are a specialized financial analyst for Indian corporate filings. "
            f"You are analyzing {company_name} for Fiscal Year {fiscal_year}. "
            "You have access to vector database tools to search for filing documents. "
            "Always use the tools to retrieve information before answering. "
            "Do not make up numbers."
            "FORMATTING: with no markdown code blocks.\n\n"
        )