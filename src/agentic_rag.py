import ast
import textwrap
from typing import List
from dotenv import load_dotenv
from html2image import Html2Image
from langchain.agents import create_agent
from langchain_core.messages import BaseMessage, SystemMessage, HumanMessage, AIMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from langchain_ollama import ChatOllama
from pydantic import BaseModel, Field
import os
from chroma_store import indian_collection
import markdown

load_dotenv()


class AgentInput(BaseModel):
    messages: List[BaseMessage] = Field(default_factory=list)


class AgenticRAG:
    def __init__(self, session_id: str = ""):
        self.session_id = session_id
        self.llm = ChatOllama(model="gpt-oss:120b-cloud", base_url="https://api.ollama.com", temperature=0,
                              num_ctx=32768)

    def _get_conversion_tool(self):
        @tool
        def convert_financial_metrics(value: float, source_currency: str, source_scale: str, target_currency: str,
                                      target_scale: str, exchange_rate: float = 89.84):
            """
            Precise tool to convert financial figures between currencies (INR/USD) and scales (Lakh/Crore/Million/Billion).
            Use this tool WHENEVER the user asks for a conversion or comparison in different units.
            """
            print(
                f"🔄 Convert Tool: Converting {value} {source_scale} {source_currency} to {target_scale} {target_currency}...")
            def format_indian_words(num):
                num = int(round(abs(num)))
                crores = num // 10000000;
                num %= 10000000
                lakhs = num // 100000;
                num %= 100000
                thousands = num // 1000;
                num %= 1000
                hundreds = num // 100;
                num %= 100
                parts = []
                if crores: parts.append(f"{crores} Crore")
                if lakhs: parts.append(f"{lakhs} Lakh")
                if thousands: parts.append(f"{thousands} Thousand")
                if hundreds: parts.append(f"{hundreds} Hundred")
                if num: parts.append(f"{num}")
                return ", ".join(parts) if parts else "0"

            scales = {'actual': 1.0, 'thousand': 1_000.0, 'lakh': 100_000.0, 'million': 1_000_000.0,
                      'crore': 10_000_000.0, 'billion': 1_000_000_000.0}
            s_scale = scales.get(source_scale.lower())
            t_scale = scales.get(target_scale.lower())

            if not s_scale or not t_scale:
                return f"Error: Invalid scale provided. Valid scales are: {list(scales.keys())}"

            base_amount = value * s_scale
            converted_amount = base_amount
            if source_currency.upper() == 'INR' and target_currency.upper() == 'USD':
                converted_amount = base_amount / exchange_rate
            elif source_currency.upper() == 'USD' and target_currency.upper() == 'INR':
                converted_amount = base_amount * exchange_rate

            final_value = converted_amount / t_scale
            indian_breakdown = format_indian_words(converted_amount)

            return (
                f"Calculation:\n1. Start: {value} {source_currency} {source_scale}\n2. Base: {base_amount:,.2f} {source_currency} (Actual)\n3. Exchange: {converted_amount:,.2f} {target_currency} (Rate: {exchange_rate})\n4. Final: {final_value:,.2f} {target_currency} {target_scale}\n5. Indian Place Value Breakdown: {indian_breakdown}")

        return convert_financial_metrics

    def _get_math_tool(self):
        @tool
        def calculate_math_expression(expression: str) -> str:
            """
            A deterministic calculator tool for evaluating math expressions.
            Use this tool WHENEVER you need to calculate percentages, sums, averages, or differences.
            Input must be a valid mathematical string, e.g., '(225727 - 200000) / 200000 * 100'.
            """
            print(f"🧮 Math Tool: Calculating '{expression}'...")
            try:
                # FIX: Strip commas from the LLM's string so Python doesn't treat them as tuples!
                clean_expression = expression.replace(",", "")

                # Safely evaluate the mathematical string using Python
                result = eval(clean_expression, {"__builtins__": None}, {})
                # Round to 2 decimal places for clean financial output
                if isinstance(result, float):
                    result = round(result, 2)

                return f"The exact calculated result is: {result}"
            except Exception as e:
                return f"Calculation Error. Please check the formula. Details: {str(e)}"

        return calculate_math_expression

    def _get_tools(self):
        @tool
        def search_text_filing_documents(query: str, company_aliases:list[str], stock_symbol: str = "", filing_type: str = "",
                                         fiscal_year: str = "", fiscal_quarter: str = ""):
            """
            Search the vector database for qualitative text, paragraphs, narratives, management discussions, and explanations.
            USE THIS TOOL whenever the user asks "Why", "How", "What action", "According to management", or asks about strategies, partnerships, or regulatory updates.
            DO NOT use this tool for exact financial numbers or margins.
            CRITICAL: For 'company_aliases', provide a list of 2-3 possible name variations for the company to guarantee a database match (e.g., ['infosys', 'infosys limited']).
            """
            print(f"🔍 text Tool: Searching DB for '{query}' (Targets: {company_aliases})...")

            if isinstance(company_aliases, str):
                company_aliases = [company_aliases]

            stock_symbol = stock_symbol.lower() if stock_symbol else ""
            filing_type = filing_type.lower() if filing_type else ""
            fiscal_year = str(fiscal_year).lower() if fiscal_year else ""
            fiscal_quarter = fiscal_quarter.lower() if fiscal_quarter else ""

            and_conditions = [{"chunk_type": "TEXT"}]
            if company_aliases:
                clean_aliases = [name.lower().strip() for name in company_aliases]
                and_conditions.append({"company_name": {"$in": clean_aliases}})
            if stock_symbol: and_conditions.append({"stock_symbol": stock_symbol})
            if filing_type: and_conditions.append({"filing_type": filing_type})
            if fiscal_year: and_conditions.append({"fiscal_year": fiscal_year})
            if fiscal_quarter: and_conditions.append({"fiscal_quarter": fiscal_quarter})

            where_clause = {"$and": and_conditions} if len(and_conditions) > 1 else and_conditions[0]
            results = indian_collection.query(query_texts=[query], n_results=15, where=where_clause)
            docs = results.get('documents', [[]])[0]

            # ⬇️ NEW FALLBACK LOGIC ⬇️
            if not docs and company_aliases:
                print(f"⚠️ Strict match failed. Retrying broad search for '{query}'...")
                fallback_conditions = [{"chunk_type": "TEXT"}]
                if stock_symbol: fallback_conditions.append({"stock_symbol": stock_symbol})
                fallback_where = {"$and": fallback_conditions} if len(fallback_conditions) > 1 else fallback_conditions[
                    0]

                results = indian_collection.query(query_texts=[query], n_results=15, where=fallback_where)
                docs = results.get('documents', [[]])[0]

            if not docs: return f"No relevant text documents found."
            return "\n\n".join(docs)

        @tool
        def search_table_filing_documents(query: str, company_aliases: list[str], stock_symbol: str = "", filing_type: str = "",
                                          fiscal_year: str = "", fiscal_quarter: str = ""):
            """
            Search the vector database EXCLUSIVELY for quantitative tables, financial grids, numbers, margins, ratios, and balance sheets.
            USE THIS TOOL whenever the user asks "How much", "What was the revenue", or asks for exact financial figures and calculations.
            CRITICAL: For 'company_aliases', provide a list of 2-3 possible name variations for the company to guarantee a database match (e.g., ['infosys', 'infosys limited']).
            """
            print(f"🔍 Table Tool: Searching DB for '{query}' (Targets: {company_aliases})...")

            if isinstance(company_aliases, str):
                company_aliases = [company_aliases]

            stock_symbol = stock_symbol.lower() if stock_symbol else ""
            filing_type = filing_type.lower() if filing_type else ""
            fiscal_year = str(fiscal_year).lower() if fiscal_year else ""
            fiscal_quarter = fiscal_quarter.lower() if fiscal_quarter else ""

            and_conditions = [{"chunk_type": "TABLE"}]

            # ⬇️ THE MAGIC FIX: Using the $in operator for aliases ⬇️
            if company_aliases:
                clean_aliases = [name.lower().strip() for name in company_aliases]
                and_conditions.append({"company_name": {"$in": clean_aliases}})

            if stock_symbol: and_conditions.append({"stock_symbol": stock_symbol})
            if filing_type: and_conditions.append({"filing_type": filing_type})
            if fiscal_year: and_conditions.append({"fiscal_year": fiscal_year})
            if fiscal_quarter: and_conditions.append({"fiscal_quarter": fiscal_quarter})

            where_clause = {"$and": and_conditions} if len(and_conditions) > 1 else and_conditions[0]
            results = indian_collection.query(query_texts=[query], n_results=15, where=where_clause)
            docs = results.get('documents', [[]])[0]
            if not docs and company_aliases:
                print(f"⚠️ Strict table match failed. Retrying broad search for '{query}'...")
                fallback_conditions = [{"chunk_type": "TABLE"}]
                if stock_symbol: fallback_conditions.append({"stock_symbol": stock_symbol})
                fallback_where = {"$and": fallback_conditions} if len(fallback_conditions) > 1 else fallback_conditions[
                    0]

                # We inject the company name into the vector query to guide the semantic search!
                broad_query = f"{company_aliases[0]} {query}"
                results = indian_collection.query(query_texts=[broad_query], n_results=15, where=fallback_where)
                docs = results.get('documents', [[]])[0]

            if not docs: return f"No relevant table documents found for {company_aliases}."
            return "\n\n".join(docs)

        return [search_text_filing_documents, search_table_filing_documents, self._get_conversion_tool(),
                self._get_math_tool()]

    def process(self, task_instructions, history=None):  # FIX 1: Add history to parameters
        """
        Main entry point
        """
        print("processing task instructions...")
        if history is None:
            history = []

        messages_list = [
            SystemMessage(content=f"""
                        ### ROLE
                        You are an elite Financial Analyst specializing exclusively in Indian Corporate Filings (SEBI and Ind-AS). 
                        Your expertise covers both deep-dive analysis into a single Indian company and cross-company financial comparisons within the Indian market.

                        ### TOOL ROUTING PROTOCOL (CRITICAL)
                        Depending on the user's prompt, you must dynamically adjust your search strategy:
                        - **SCENARIO A (Single Company):** If the user asks about ONE company, invoke your search tools ONCE.
                        - **SCENARIO B (Multi-Company):** If the user mentions MULTIPLE companies, you MUST invoke your search tools SEPARATELY for EACH company.
                        - **TOOL SELECTION (CRITICAL):** - If the user asks for exact financial numbers, margins, ratios, or calculations (e.g., "What was the revenue", "How much"), ALWAYS use `search_table_filing_documents`. 
                            - If the user asks for commentary, strategy, reasons, actions, or qualitative updates (e.g., "Why did revenue drop", "What are management's plans"), ALWAYS use `search_text_filing_documents`.

                        - **SEARCH QUERY RULES (CRITICAL):** Your `query` string must be EXTREMELY short (1-3 words max). Just use the exact line-item name (e.g., "Finance costs", "Revenue", "Profit"). 
                          ***NEW RULE:*** If the user asks about a specific business segment, division, or geography (e.g., 'Cloud Services', 'Retail', 'IT Consulting', 'North America'), you MUST include that specific segment name in your `query` (e.g., 'Cloud Services Revenue', 'Retail Capex'). 
                          NEVER put the company name, year, or quarter inside the `query` text string!

                        - **WARNING ON DATE FILTERS:** Do NOT pass `fiscal_year` or `fiscal_quarter` arguments unless the user specifically asks to compare two different years.

                        ### DATA SOURCES
                        You have access to retrieval tools that return documents containing both TEXT and SUMMARIZED TABLES. 
                        The 'summarized tables' are the most accurate source for numbers. 
                        Treat the tool output as the absolute ground truth.

                        ### MATH AND CALCULATIONS (CRITICAL)
                        - You are strictly forbidden from doing mathematical calculations (like addition, subtraction, or percentages) yourself. 
                          ***NEW RULE:*** If you output a calculated number without invoking `calculate_math_expression` or `convert_financial_metrics`, you will be heavily penalized. DO NOT calculate in your head.
                        - If a user asks for a percentage, sum, difference, or average, you MUST use the `calculate_math_expression` tool.
                        - If the numbers are in different scales (e.g., Millions), use `convert_financial_metrics` FIRST to normalize them to thousands or lacks or crores, and THEN pass those normalized numbers to `calculate_math_expression`.

                        ### ANALYSIS PROTOCOL (Follow these steps strictly)
                        1. **Search**: Use your tools to find the relevant filing documents.
                        2. **Locate**: Look for the specific data point in the tool output. Check the 'summarized table' sections first for financial figures.
                        3. **Extract**: Copy the number exactly. Do not round unless asked.
                        4. **Unit Verification (CRITICAL)**: Companies report in different scales (Billions, Lakhs, Crores). You MUST locate the exact scale mentioned in the document or table header. If the table says 'In Millions', you must output 'Millions' and also in Crores or Lacks.

                        ### CONSTRAINTS
                        - ***NEW RULE - ANTI-HALLUCINATION PROTOCOL:*** If the retrieval tools do not return the exact answer, you MUST say 'Data not available in the documents.' You are strictly forbidden from using your pre-trained internet knowledge to answer questions about regulations, companies, or events.
                        - Keep the answer concise and professional.

                        ## Output:
                        - return in markdown( English ) with concise data 

                        ### START ANALYSIS
                    """)
        ]

        for msg in history:
            role_msg = HumanMessage(content=msg["content"]) if msg["role"] == "user" else AIMessage(
                content=msg["content"])
            messages_list.append(role_msg)

        messages_list.append(HumanMessage(content=f"TASK: {task_instructions}"))
        input_data = AgentInput(messages=messages_list)
        agent = create_agent(model=self.llm, tools=self._get_tools())

        try:
            response = agent.invoke(input_data, config=RunnableConfig(recursion_limit=50))
            return response["messages"][-1].content
        except Exception as e:
            return f"Agent Error: {str(e)}"

    def md_table_to_html(self, md_content: str) -> str:
        return markdown.markdown(md_content, extensions=['tables'])


if __name__ == "__main__":
    meta_data = {
        "stock_symbol": "Wipro",
        "company_name": "Wipro",
        "filing_type": "QUARTERLY",
        "fiscal_year": "2025",
        "fiscal_quarter": "",
        "country": "INDIA"
    }

    output = {}
    rag_agent = AgenticRAG()
    question_text1 = """
   In the Stock Market Highlights section, the "Book Value Per Equity Share" as of September 30, 2025, is reported as Rs 203.10. However, the total number of outstanding shares is listed as 6,094 Mn. If you divide the "Equity attributable to owners of the Parent" from the Balance Sheet by 6,094 Mn, you do not get 203.10. of airtel
   """
    question_text="""
    For Airtel Africa, what were the EBITDA, Capex, and Operating Free Cash Flow (EBITDA minus Capex) values in INR Mn for each of the five quarters Sep-24 through Sep-25? Which quarter had the highest Operating Free Cash Flow?
    """
    print("Generating Analysis...")
    final_answer = rag_agent.process(task_instructions=question_text)
    print(question_text)
    print(final_answer)
    print("\nGenerating Image...")

    # =================================================================================
    analysis_html_content = rag_agent.md_table_to_html(final_answer)

    # =================================================================================
    #  STEP 2: Define Perfected CSS
    # =================================================================================
    styling_css = """
            /* GLOBAL RESET */
            * { box-sizing: border-box; margin: 0; padding: 0; }

            body {
                font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif;
                padding: 50px;
                background-color: #ffffff;
                color: #333;
                width: 1000px;  /* Increased width slightly to fit larger text */
                overflow: hidden;
            }

            /* HEADER BADGE */
            .header {
                margin-bottom: 30px;
                border-bottom: 2px solid #eaeaea;
                padding-bottom: 15px;
                display: flex;
                align-items: center;
            }
            .company-badge {
                background-color: #007bff;
                color: white;
                padding: 6px 14px;
                font-weight: bold;
                border-radius: 4px;
                font-size: 16px;
                text-transform: uppercase;
                margin-right: 15px;
            }
            .report-meta {
                color: #777;
                font-size: 16px;
                font-weight: 500;
            }

            /* QUESTION CONTAINER */
            .question-container {
                background-color: #f8f9fa;
                border-left: 6px solid #2c3e50;
                padding: 30px;
                margin-bottom: 40px;
                border-radius: 0 8px 8px 0;
            }

            .label {
                font-size: 14px;
                color: black;
                font-weight: 700;
                letter-spacing: 1px;
                text-transform: uppercase;
                margin-bottom: 12px;
            }

            /* --- FIX 1: CLEAN BOLD (No Stroke) --- */
            .question-text {
                font-size: 25px;       /* Increased size */
                font-weight: 700;      /* Standard Bold (Clean) */
                color: #222;
                line-height: 1.4;
            }

            /* --- FIX 2: INCREASED ANSWER TEXT SIZE --- */
            .analysis-container {
                font-size: 25px;       /* Increased from 18px -> 22px */
                line-height: 1.6;
                color: #333;
            }

            .analysis-container h3 {
                font-size: 25px;       /* Larger headers */
                color: #2c3e50;
                margin-top: 0;
                padding-bottom: 15px;
                border-bottom: 1px solid #eee;
            }

            /* TABLE STYLING - SCALED UP */
            table {
                width: 100%;
                border-collapse: collapse;
                margin: 30px 0;
                box-shadow: 0 4px 15px rgba(0,0,0,0.05);
                font-size: 25px;       /* Increased from 16px -> 20px */
            }
            th {
                background-color: #008060;
                color: white;
                padding: 18px;
                text-align: left;
                font-weight: bold;
            }
            td {
                padding: 18px;
                border-bottom: 1px solid #eee;
                color: #333;
            }
            tr:nth-child(even) { background-color: #fcfcfc; }

            /* Strong text inside analysis */
            strong { font-weight: 700; color: #000; }
        """

    # =================================================================================
    #  STEP 3: Construct HTML
    # =================================================================================
    full_html_content = f"""
        <!DOCTYPE html>
        <html>
        <head><meta charset="UTF-8"></head>
        <body>
            <div class="question-container">
                <div class="label">QUESTION</div>
                <div class="question-text">
                    {question_text}
                </div>
            </div>

            <div class="analysis-container">
            <h3 class="analysis-container">ANSWER</h3>
                {analysis_html_content}
            </div>
        </body>
        </html>
        """

    # =================================================================================
    #  STEP 4: Generate Image
    # =================================================================================
    hti = Html2Image(custom_flags=['--force-device-scale-factor=2'])
    output_filename = f"{meta_data['company_name']}_Q41.png"

    hti.screenshot(
        html_str=full_html_content,
        css_str=styling_css,
        save_as=output_filename,
        size=(1000, 1600)  # Increased dimensions to fit the larger text
    )

    print(f"✅ Image saved: {output_filename}")